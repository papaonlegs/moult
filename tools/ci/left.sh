#!/usr/bin/env bash
# Measures how often a purged text stays in the memory of `moult serve`: on each two
# processors two servers and a busy loop. Prints the sum, for GitHub's summary too.
# What was measured stands in docs/limits.md. More than one in a hundred is a fault.
#
#   tools/ci/left.sh MOULT SECONDS
set -euo pipefail
moult=$(realpath "${1:?usage: left.sh MOULT SECONDS}")
seconds=${2:?usage: left.sh MOULT SECONDS}
here=$(cd "$(dirname "$0")/../.." && pwd)
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
last=$(($(nproc) - 1))
for ((c = 0; c + 1 <= last || c == 0; c += 2)); do
    cpus=$c-$((c + 1 > last ? last : c + 1))
    for k in 1 2; do
        taskset -c "$cpus" python3 -B "$here/tests/hosts/left.py" "$moult" "$seconds" >"$logs/$c.$k" 2>&1 </dev/null &
    done
    taskset -c "$cpus" timeout $((seconds + 20)) sh -c 'while :; do :; done' &
done
wait || true
cat "$logs"/*
# A server without its line at the end was cut off: maybe the very one that keeps copies.
missing=$(grep -L '^{' "$logs"/* || true)
[ -z "$missing" ] || echo "cut off before its end: $(wc -l <<<"$missing") of $(ls "$logs" | wc -l)"
cat "$logs"/* | { grep '^{' || true; } | python3 -c '
import json, os, sys
all = [json.loads(line) for line in sys.stdin]
sum_of = {name: sum(one[name] for one in all) for name in ("runs", "broken", "purges", "after8", "stayed")}
line = "{purges} purges and restores: {after8} with a copy after 8 seconds, {stayed} kept it; ".format(**sum_of)
line += "slowest {} s; {runs} runs, {broken} broken off by another check".format(max([one["slowest"] for one in all] or [0]), **sum_of)
print(line)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write("**What a purge leaves in the memory of `moult serve`:** " + line + "\n")
if sum_of["purges"] < 20 or sum_of["stayed"] > max(1, sum_of["purges"] // 100):
    sys.exit("too few purges to say anything, or too many copies left")
'
[ -z "$missing" ]
