#!/usr/bin/env bash
set -euo pipefail
new="$(realpath "${1:?moult binary}")"
room="$(mktemp -d)"
trap 'rm -rf "$room"' EXIT
old="$room/moult-0.3.1"
curl -fsSL https://github.com/papaonlegs/moult/releases/download/v0.3.1/moult-0.3.1-linux-x86_64.tar.gz -o "$room/release.tar.gz"
expected=88c053442743307feac0b63ba3d61b19a9d02b927508b5ee3176ef535ebc2fb3
printf '%s  %s\n' "$expected" "$room/release.tar.gz" | sha256sum -c -
tar -xOf "$room/release.tar.gz" moult >"$old"
chmod 700 "$old"
[[ "$("$old" --version)" == "moult 0.3.1" ]]

export MOULT_DIR="$room/store" MOULT_SESSION=test-agent
"$old" init
"$old" remember --kind fact --scope project:mill "The violet lever is down."
"$old" remember --kind promise "I will count the clips."
"$old" remember --kind status --key session/test-agent "Queued for tomorrow."
# The presentation's relative age may change between two invocations.
without_age() { sed -E 's/ [0-9]+[smhd]( |,|$)/ AGE\1/g'; }
read_each() { local binary="$1"; shift; for id in "$@"; do "$binary" get "$id"; done; }
read_each "$old" 1 2 3 | without_age >"$room/old"
read_each "$new" 1 2 3 | without_age >"$room/new"
cmp "$room/old" "$room/new"
env -u MOULT_SESSION PYTHONPATH=tests/hosts python3 - "$new" "$room" <<'PYTHON'
from pathlib import Path
import sys
from sessions import Session, stored
session = Session(sys.argv[1], "downgrade-fixture", Path(sys.argv[2]))
try:
    assert stored(session.tool("moult_remember", kind="fact", text="The third clamp is brass.")) == "4"
finally:
    session.close()
PYTHON
"$old" remember --kind log "The clamps were counted."
read_each "$new" 1 2 3 4 5 | without_age >"$room/new"
read_each "$old" 1 2 3 4 5 | without_age >"$room/old"
cmp "$room/old" "$room/new"
if [[ "${2:-}" == --speed ]]; then
    python3 tests/hosts/speed.py "$old" "$new"
fi
