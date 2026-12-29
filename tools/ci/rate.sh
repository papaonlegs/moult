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
wait "${pids[@]}"; pkill -P $$ timeout
for f in "$logs"/*; do echo "== $f"; cat "$f"; done
