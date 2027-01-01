#!/usr/bin/env bash
# Installs the release before the latest one through a public way, upgrades it
# through the same way, and goes back to it. Needs the whole history of the branch.
set -euo pipefail

raw=https://raw.githubusercontent.com/papaonlegs/moult
branch=${BRANCH:-main}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/home" "$work/project/.git"

# The newest commit of a file whose version isn't the one that the branch has.
before() {
    local repo=$1 file=$2 pattern=$3 now then commit
    now=$(git -C "$repo" show "origin/$branch:$file" | sed -n "$pattern" | head -1)
    for commit in $(git -C "$repo" log --first-parent --format=%H "origin/$branch" -- "$file"); do
        then=$(git -C "$repo" show "$commit:$file" | sed -n "$pattern" | head -1)
        [[ $then == "$now" ]] || { printf '%s %s %s\n' "$commit" "$then" "$now"; return; }
    done
    echo "no release before $now in $file" >&2
    return 1
}

case "${1:?usage: public-upgrade.sh installer|homebrew}" in
    installer)
        found=$(before . install.sh "s/^ *version='\(.*\)'.*/\1/p")
        read -r commit old new <<< "$found"
        program="$work/bin/moult"
        put() {
            curl -fsSL "$raw/$1/install.sh" -o "$work/install.sh"
            HOME="$work/home" MOULT_BIN="$work/bin" sh "$work/install.sh"
        }
        put_old() { put "$commit"; }
        put_new() { put "$branch"; }
        ;;
    homebrew)
        if ! command -v brew >/dev/null && [[ $(uname -s) == Linux ]]; then
            brew_env=$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)
            eval "$brew_env"
        fi
        export HOMEBREW_NO_AUTO_UPDATE=1
        brew tap papaonlegs/tap
        tap=$(brew --repository papaonlegs/tap)
        found=$(before "$tap" Formula/moult.rb 's#.*/download/v\([0-9.]*\)/.*#\1#p')
        read -r commit old new <<< "$found"
        program="$(brew --prefix)/bin/moult"
        put_old() { git -C "$tap" checkout -q "$commit"; brew install papaonlegs/tap/moult; }
        put_new() { git -C "$tap" checkout -q "$branch"; brew upgrade papaonlegs/tap/moult; }
        ;;
    *) echo 'Expected installer or homebrew' >&2; exit 2 ;;
esac

in_store() {
    (cd "$work/project" && env -i HOME="$work/home" PATH="$PATH" MOULT_DIR="$work/store" \
        bash -euo pipefail -s -- "$program" "$@")
}

printf 'From %s to %s\n' "$old" "$new"
put_old
in_store "$old" <<'OLD'
program=$1
age='1s/ [0-9]*[smhdw] / /'
test "$("$program" --version)" = "moult $2"
"$program" init
"$program" setup codex --yes
"$program" setup claude --yes
"$program" remember --kind fact 'The copper kettle is in the cedar cellar.'
"$program" remember --kind decision 'The brass lamp stays in the hall.'
"$program" get 1 | sed "$age" > ../before-1.txt
"$program" get 2 | sed "$age" > ../before-2.txt
OLD
cp -L "$program" "$work/released-before"

put_new
in_store "$new" "$work/released-before" <<'NEW'
program=$1
old=$3
# How long ago it was written is the one thing that may differ.
age='1s/ [0-9]*[smhdw] / /'
test "$("$program" --version)" = "moult $2"
"$program" selftest
"$program" check
"$program" get 1 | grep -F 'The copper kettle is in the cedar cellar.'
"$program" get 2 | grep -F 'The brass lamp stays in the hall.'
"$program" search 'cedar kettle' | grep -F 'The copper kettle is in the cedar cellar.'
"$program" remember --kind fact 'The silver spoon is under the blue bowl.'
for agent in codex claude; do
    printf '== %s, settings of the release before\n' "$agent"
    "$program" setup "$agent" --check || printf 'setup %s --check: exit %s\n' "$agent" "$?"
    "$program" setup "$agent" --yes
    "$program" setup "$agent" --check
done
# Whoever goes back finds every note, also the new one.
"$old" check
"$old" get 1 | sed "$age" | cmp - ../before-1.txt
"$old" get 2 | sed "$age" | cmp - ../before-2.txt
"$old" search 'silver spoon' | grep -F 'The silver spoon is under the blue bowl.'
for agent in codex claude; do "$program" setup "$agent" --undo --yes; done
NEW
printf 'Upgraded from %s to %s and back\n' "$old" "$new"
