#!/usr/bin/env bash
set -euo pipefail

candidate=$(realpath "${1:?usage: upgrade.sh CANDIDATE}")
root=$(cd "$(dirname "$0")/../.." && pwd)
test -x "$candidate"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

repo=https://github.com/papaonlegs/moult

# As in released.sh: GitHub's API would refuse many runners without a login.
latest=$(curl -fsS -o /dev/null -w '%{redirect_url}' "$repo/releases/latest")
tag=${latest##*/}
[[ $latest == "$repo/releases/tag/$tag" && $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo "unexpected address of the latest release: $latest" >&2; exit 1; }
filename="moult-${tag#v}-linux-x86_64.tar.gz"
curl -fsSL "$repo/releases/download/$tag/SHA256SUMS" -o "$work/SHA256SUMS"
checksum=$(awk -v name="$filename" '$2 == name || $2 == "*" name { print $1 }' "$work/SHA256SUMS")
[[ $checksum =~ ^[0-9a-f]{64}$ ]] || { echo "no single SHA-256 for $filename" >&2; exit 1; }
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

# What the released program changes, a session of this one is told.
chmod +x "$work/released"
MOULT_OLD=$work/released python3 "$root/tests/given/run.py" "$candidate" Cases.test_old_writer Cases.test_old_writer_leaves_guards
