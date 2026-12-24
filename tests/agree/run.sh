#!/bin/bash
# The shell against the model, in several processes.
#
#   tests/agree/run.sh ./agree SEED SEQUENCES [STEPS] [PROCESSES]
#
# Each process takes its own share of the sequences, so that together they do
# the same ones as `agree SEED SEQUENCES STEPS` alone. The first difference of
# each process is printed with the line that does it again.
set -u
agree=$(realpath "${1:?which program?}"); seed=${2:-1}; all=${3:-1000}; steps=${4:-30}; procs=${5:-$(nproc)}
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
each=$(((all + procs - 1) / procs)); began=$(date +%s.%N); pids=()
for p in $(seq 0 $((procs - 1))); do
    first=$((p * each)); count=$each
    [ $((first + count)) -gt "$all" ] && count=$((all - first))
    [ "$count" -le 0 ] && continue
    "$agree" "$seed" "$count" "$steps" "$first" >"$dir/$p.log" 2>&1 & pids+=($!)
done
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=$((failed + 1)); done
took=$(echo "$(date +%s.%N) - $began" | bc)
for log in "$dir"/*.log; do
    grep -q "^PASS: " "$log" || { cut -c1-3000 "$log" | tail -30; echo; }
done
cat "$dir"/*.log | grep -E "^ +[a-z ]+: [0-9]+ accepted" | sed -E 's/^ +//; s/: ([0-9]+) accepted, ([0-9]+) refused/\t\1\t\2/' |
    awk -F'\t' '{ a[$1] += $2; r[$1] += $3 } END { for (k in a) printf "%16s: %d accepted, %d refused\n", k, a[k], r[k] }' | sort
done=$(cat "$dir"/*.log | grep "^PASS: " | sed -E 's/.*sequences ([0-9]+) to ([0-9]+), ([0-9]+) steps.*/\1 \2 \3/' | awk '{ s += $2 - $1; t += $3 } END { print s + 0, t + 0 }')
echo "$done" | { read sequences stepped; echo "$sequences of $all sequences agree, $stepped steps, seed $seed, ${#pids[@]} processes, $took s, $(echo "$sequences / $took" | bc) sequences a second"; }
[ "$failed" = 0 ] && [ "${done%% *}" = "$all" ] && echo PASS || { echo "FAIL: $failed processes found a difference or fell over"; exit 1; }
