#!/bin/bash
# Bad bytes for every reader, in several processes.
#
#   tests/fuzz/run.sh ./fuzz SEED ROUNDS [PROCESSES] [SECONDS]
#
# A process that hasn't ended after SECONDS (600 if not given) is stopped, and
# so is one that falls over: both are failures, and the round it was in is
# named, with the line that does it again.
set -u
fuzz=$(realpath "${1:?which program?}"); seed=${2:-1}; all=${3:-10000}; procs=${4:-$(nproc)}; limit=${5:-600}
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
each=$(((all + procs - 1) / procs)); began=$(date +%s.%N); pids=(); firsts=()
for p in $(seq 0 $((procs - 1))); do
    first=$((p * each)); count=$each
    [ $((first + count)) -gt "$all" ] && count=$((all - first))
    [ "$count" -le 0 ] && continue
    mkdir "$dir/$p"
    FUZZ_TMP="$dir/$p" timeout -s KILL "$limit" "$fuzz" "$seed" "$count" "$first" >"$dir/$p.log" 2>&1 & pids+=($!); firsts+=($p)
done
failed=0
for at in "${!pids[@]}"; do
    wait "${pids[$at]}"; rc=$?; p=${firsts[$at]}
    [ $rc = 0 ] && continue
    failed=$((failed + 1))
    if [ $rc != 1 ]; then
        round=$(cat "$dir/$p"/fuzz-*/round 2>/dev/null)
        [ $rc = 137 ] && echo "FAILURE: a round didn't end within $limit s: round $round" || echo "FAILURE: the program fell over (exit $rc) in round $round"
        echo "again: fuzz $seed 1 $round"
    fi
    cut -c1-3000 "$dir/$p.log" | tail -12; echo
done
took=$(echo "$(date +%s.%N) - $began" | bc)
cat "$dir"/*.log | grep -E "^ +[a-z ]+: [0-9]+ rounds" | sed -E 's/^ +//; s/: ([0-9]+) rounds, taken in ([0-9]+), refused in ([0-9]+), slowest ([0-9]+) ms/\t\1\t\2\t\3\t\4/' |
    awk -F'\t' '{ n[$1] += $2; t[$1] += $3; r[$1] += $4; if ($5 > s[$1]) s[$1] = $5 } END { for (k in n) printf "%10s: %d rounds, taken in %d, refused in %d, slowest %d ms\n", k, n[k], t[k], r[k], s[k] }' | sort
done=$(cat "$dir"/*.log | grep "^PASS: " | sed -E 's/.*rounds ([0-9]+) to ([0-9]+),.*/\1 \2/' | awk '{ s += $2 - $1 } END { print s + 0 }')
echo "$done of $all rounds without a failure, seed $seed, ${#pids[@]} processes, $took s"
[ "$failed" = 0 ] && [ "$done" = "$all" ] && echo PASS || { echo "FAIL: $failed processes found a failure, fell over or didn't end"; exit 1; }
