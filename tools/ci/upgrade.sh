#!/usr/bin/env bash
set -euo pipefail

candidate=$(realpath "${1:?usage: upgrade.sh CANDIDATE}")
test -x "$candidate"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

repo=https://github.com/papaonlegs/moult
metadata=$(curl -fsSL https://api.github.com/repos/papaonlegs/moult/releases/latest)
read -r tag filename checksum < <(python3 -c '
import json, re, sys
release = json.load(sys.stdin)
tag = release["tag_name"]
if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
    sys.exit(f"unexpected release tag: {tag}")
filename = f"moult-{tag[1:]}-linux-x86_64.tar.gz"
asset, = (asset for asset in release["assets"] if asset["name"] == filename)
digest = asset["digest"]
if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
    sys.exit(f"missing SHA-256 for {filename}")
print(tag, filename, digest.removeprefix("sha256:"))
' <<< "$metadata")
curl -fsSL "$repo/releases/download/$tag/$filename" -o "$work/release.tar.gz"
printf '%s  %s\n' "$checksum" "$work/release.tar.gz" | sha256sum --check
tar -xzOf "$work/release.tar.gz" moult > "$work/released"

mkdir -p "$work/home/.local/bin" "$work/project/.git"
cd "$work/project"
env -i HOME="$work/home" PATH="$PATH" MOULT_DIR="$work/store" \
    bash -euo pipefail -s -- "$work/released" "$candidate" "${tag#v}" <<'CHECK'
released=$1
candidate=$2
version=$3
program="$HOME/.local/bin/moult"
install -m 755 "$released" "$program"
test "$("$program" --version)" = "moult $version"
"$program" init
"$program" setup codex --yes
"$program" remember --kind fact 'The copper kettle is in the cedar cellar.'

find_note() {
    "$program" search "$1" > result.txt
    grep -F "$2" result.txt
}

install -m 755 "$candidate" "$program"
printf 'Upgraded to %s\n' "$("$program" --version)"
"$program" check
"$program" setup codex --check
find_note 'cedar kettle' 'The copper kettle is in the cedar cellar.'
"$program" remember --kind fact 'The silver spoon is under the blue bowl.'

install -m 755 "$released" "$program"
test "$("$program" --version)" = "moult $version"
"$program" check
"$program" setup codex --check
find_note 'cedar kettle' 'The copper kettle is in the cedar cellar.'
find_note 'silver spoon' 'The silver spoon is under the blue bowl.'
"$program" setup codex --undo --yes
CHECK
