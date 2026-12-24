#!/bin/bash
# Readers beside busy writers.
#
#   tests/readers/run.sh ./moult ./kill [READERS] [WRITERS] [SECONDS]
#
# Every search has to answer with a note that was there from the start. `kill`
# is the program of tests/kill, used only for its writers.
set -u
moult=$(realpath "${1:?which program?}"); kill=$(realpath "${2:?which writer?}")
readers=${3:-10}; writers=${4:-4}; seconds=${5:-20}
dir=$(mktemp -d) || exit 2
export MOULT_DIR=$dir/store MOULT_SESSION=quiet-heron
trap 'command kill -9 $(jobs -p) 2>/dev/null; rm -rf "$dir"' EXIT
"$moult" init && "$moult" remember --kind fact "The copper kettle is in the cedar cellar." >/dev/null || exit 2
writing=()
for w in $(seq "$writers"); do "$kill" write "$MOULT_DIR" "w$w" 100000 >/dev/null 2>&1 & writing+=($!); done
end=$((SECONDS + seconds)); reading=()
for r in $(seq "$readers"); do
    (while [ $SECONDS -lt $end ]; do
        began=$(date +%s%N)
        if "$moult" search "copper kettle" 2>&1 | grep -q "copper kettle"; then what=ok; else what=NOT; fi
        echo "$what $((($(date +%s%N) - began) / 1000000))"
    done) >"$dir/r$r" & reading+=($!)
done
wait "${reading[@]}"
command kill -9 "${writing[@]}" 2>/dev/null; wait "${writing[@]}" 2>/dev/null
all=$(cat "$dir"/r* | wc -l); bad=$(cat "$dir"/r* | grep -c NOT)
cat "$dir"/r* | awk '{ print $2 }' | sort -n | awk '{ a[NR] = $1 } END { printf "%d searches, median %d ms, 95th %d ms, slowest %d ms\n", NR, a[int(NR * 0.5) + 1], a[int(NR * 0.95) + 1], a[NR] }'
written=$("$moult" status | head -1 | cut -d' ' -f1)
echo "$bad without an answer; $written notes in the store at the end"
[ "$bad" = 0 ] && [ "$all" -gt "$readers" ] && [ "$written" -gt 100 ] && echo PASS || { echo FAIL; exit 1; }
