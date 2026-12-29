#!/usr/bin/env bash
# rate.sh MOULT fresh|long HOW_MUCH: on each two processors two servers and a busy loop, as left.sh does it.
set -uo pipefail
here=$(cd "$(dirname "$0")/../.." && pwd); logs=$(mktemp -d); moult=$(realpath "$1"); pids=()
sha256sum "$moult"; nproc; uname -r
for ((c = 0; c < $(nproc); c += 2)); do
    for k in 1 2; do
        taskset -c "$c-$((c + 1))" timeout -s ABRT 2700 python3 -X faulthandler -B "$here/tests/hosts/rate.py" "$moult" "$2" "$3" >"$logs/$c.$k" 2>&1 </dev/null & pids+=($!)
    done
    taskset -c "$c-$((c + 1))" timeout 3000 sh -c 'while :; do :; done' &
done
# Each minute: how far each one is, and for its server the state, the processor time and what each thread waits for.
(while sleep 60; do
    echo "--- $(date +%T)"
    for f in "$logs"/*; do echo "$(basename "$f"): $(grep '^turn' "$f" | tail -1), left $(grep -c '^LEFT' "$f"), last line: $(tail -1 "$f" | cut -c1-120)"; done
    for p in $(pgrep -f 'moult-.* serve') $(pgrep -f 'python3 .*rate.py'); do
        echo "$p $(tr '\0' ' ' <"/proc/$p/cmdline" | cut -c1-60) cpu $(awk '{print $14+$15}' "/proc/$p/stat") threads $(ls "/proc/$p/task" | wc -l)$(for t in /proc/$p/task/*; do echo -n " $(awk '{print $3}' "$t/stat"):$(cat "$t/wchan")"; done)"
    done
done 2>/dev/null) & watch=$!
wait "${pids[@]}"; kill $watch; pkill -P $$ timeout
for f in "$logs"/*; do echo "== $f"; cat "$f"; done
