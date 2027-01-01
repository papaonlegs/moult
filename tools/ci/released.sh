#!/usr/bin/env bash
set -euo pipefail

repo=https://github.com/papaonlegs/moult
branch=${BRANCH:-main}
raw=https://raw.githubusercontent.com/papaonlegs/moult/$branch/install.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# The address that "latest" leads to names the release. GitHub's API would refuse
# many runners: they share addresses, and it allows few requests without a login.
# RELEASE names one that isn't the latest yet, to try it before it is.
if [[ -n ${RELEASE:-} ]]; then
    latest=$repo/releases/tag/$RELEASE
else
    latest=$(curl -fsS -o /dev/null -w '%{redirect_url}' "$repo/releases/latest")
fi
tag=${latest##*/}
[[ $latest == "$repo/releases/tag/$tag" && $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo "unexpected address of the latest release: $latest" >&2; exit 1; }

case "$(uname -s):$(uname -m)" in
    Linux:x86_64|Darwin:arm64) ;;
    *) echo 'Expected x86-64 Linux or Apple silicon macOS' >&2; exit 1 ;;
esac

case "${1:?usage: released.sh installer|homebrew}" in
    installer)
        # Run the public install line with a checksum check before sh sees it.
        # It has to be the file of the branch that this job has checked out.
        expected=$(git rev-parse HEAD:install.sh)
        curl -fsSL "$raw" -o "$work/install.sh"
        test "$(git hash-object --no-filters "$work/install.sh")" = "$expected"
        HOME="$work/home" MOULT_BIN="$work/bin" sh "$work/install.sh"
        program="$work/bin/moult"
        ;;
    homebrew)
        # Homebrew checks the archive's SHA-256 against the formula.
        if ! command -v brew >/dev/null && [[ $(uname -s) == Linux ]]; then
            brew_env=$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)
            eval "$brew_env"
        fi
        export HOMEBREW_NO_AUTO_UPDATE=1
        brew tap papaonlegs/tap
        # On main this is what everybody gets. A branch has to be there in the tap too.
        git -C "$(brew --repository papaonlegs/tap)" checkout -q "$branch"
        brew install papaonlegs/tap/moult
        program="$(brew --prefix papaonlegs/tap/moult)/bin/moult"
        ;;
    *) echo 'Expected installer or homebrew' >&2; exit 2 ;;
esac

# Discard settings and store overrides inherited from the runner.
mkdir -p "$work/home" "$work/project/.git"
cd "$work/project"
env -i HOME="$work/home" PATH="$PATH" MOULT_DIR="$work/store" \
    bash -euo pipefail -s -- "$program" "${tag#v}" <<'SMOKE'
program=$1
expected="moult $2"
actual=$("$program" --version)
if [[ "$actual" != "$expected" ]]; then
    printf 'Expected %s, the latest release, got %s\n' "$expected" "$actual" >&2
    echo 'If a release is under way, the new version is out but not the latest yet: run this again afterwards.' >&2
    exit 1
fi
"$program" selftest
"$program" init
"$program" remember --kind fact 'The copper kettle is in the cedar cellar.'
"$program" search 'cedar kettle' > search.txt
grep -F 'The copper kettle is in the cedar cellar.' search.txt
"$program" setup codex --yes
"$program" setup codex --check
"$program" setup codex --undo --yes
if "$program" setup codex --check > setup-after.txt 2>&1; then
    echo 'Codex is still set up after --undo' >&2
    exit 1
fi
grep -q '^missing  ' setup-after.txt
if grep -rq moult "$HOME/.codex"; then
    echo 'Moult is still in the Codex settings after --undo' >&2
    exit 1
fi
SMOKE
