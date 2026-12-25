#!/bin/bash
# Several processes write to one store and are killed at random moments.
#
#   tests/kill/run.sh ./kill [ROUNDS] [WRITERS] [ALONE]
#
# Then nothing that was acknowledged may be lost, and nothing that was purged
# may be left, nor numbers that were made from it. With ALONE the last round
# isn't killed, as a control.
set -u
kill=$(realpath "${1:?which program?}"); rounds=${2:-100}; writers=${3:-4}
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/logs"; "$kill" init "$dir/store" && "$kill" model "$dir/store" || exit 2
killed=0; failed=0; ended=0
for round in $(seq "$rounds"); do
    pids=()
    for w in $(seq "$writers"); do
        "$kill" write "$dir/store" "r${round}w$w" 100000 >"$dir/logs/r${round}w$w" 2>>"$dir/errors" & pids+=($!)
    done
    # And one that makes the numbers for search by meaning all the time.
    "$kill" update "$dir/store" 100000 >/dev/null 2>>"$dir/errors" & pids+=($!)
    # One after another, from 20 ms to a third of a second in.
    for pid in "${pids[@]}"; do
        sleep "0.$(printf %03d $((20 + RANDOM % 300)))"
        if command kill -9 "$pid" 2>/dev/null; then killed=$((killed + 1)); fi
    done
    for pid in "${pids[@]}"; do
        wait "$pid" 2>/dev/null; rc=$?
        [ $rc = 1 ] && failed=$((failed + 1)); [ $rc = 0 ] && ended=$((ended + 1))
    done
done
"$kill" update "$dir/store" 20 2>>"$dir/errors" & last=$!
"$kill" write "$dir/store" last 200 >"$dir/logs/last" 2>>"$dir/errors" || failed=$((failed + 1))
wait $last || failed=$((failed + 1))
echo "$killed killed, $failed stopped with an error, $ended ended by themselves"
sort "$dir/errors" | uniq -c | head
"$kill" check "$dir/store" "$dir"/logs/* | tail -12; good=${PIPESTATUS[0]}
du -sh "$dir/store" | cut -f1
[ "$good" = 0 ] && [ "$failed" = 0 ] && [ "$killed" -gt 0 ] && echo PASS || { echo FAIL; exit 1; }
