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

# Guards that the user switched on in the released program, up to this one and back.
chmod +x "$work/released"
python3 "$root/tests/hosts/guards_updown.py" "$candidate" "$work/released"

# The last release that knows no guards, whatever is the latest one.
curl -fsSL "$repo/releases/download/v0.4.8/moult-0.4.8-linux-x86_64.tar.gz" -o "$work/unguarded.tar.gz"
printf '%s  %s\n' 8244378d216b9c5154e2c44c08fc8827780dec133d302b9be2260ae42e3b114d "$work/unguarded.tar.gz" | sha256sum --check
tar -xzOf "$work/unguarded.tar.gz" moult > "$work/unguarded"

# What an older program changes, a session of this one is told. A skipped case is a fault here.
chmod +x "$work/released" "$work/unguarded"
test "$("$work/unguarded" --version)" = "moult 0.4.8"
MOULT_OLD=$work/released MOULT_UNGUARDED=$work/unguarded python3 "$root/tests/given/run.py" "$candidate" \
    Cases.test_old_writer Cases.test_old_writer_leaves_guards Cases.test_writer_without_guards 2>&1 | tee "$work/cases"
grep -q '^Ran 3 tests' "$work/cases"
if grep -q skipped "$work/cases"; then echo "a case was skipped" >&2; exit 1; fi
