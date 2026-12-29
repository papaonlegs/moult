#!/bin/bash
# tests/feedback/run.sh BINARY [ISSUE_TEMPLATE_DIR]
set -eu
moult=$(realpath "${1:?which program?}")
forms=${2:-$(dirname "$0")/../../.github/ISSUE_TEMPLATE}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export MOULT_DIR=$work/private-store-marker MOULT_SESSION=private-session-marker MOULT_PROJECT=private-project-marker
base=https://github.com/papaonlegs/moult/issues/new
agent='Show this link to your user. Only they can send it.'
secret='ghp_MadeUpTestValueWithNumbers123456789'
fail() { echo "FAIL $*" >&2; exit 1; }
out() { "$moult" "$@" >"$work/out" 2>&1 </dev/null; }
has() { grep -Fq -- "$1" "$work/out" || fail "missing $1"; }
lacks() { if grep -Fq -- "$1" "$work/out"; then fail "unexpected $1"; fi; }
link() { grep -F -- "$base" "$work/out"; }

rc=0
out feedback feature || rc=$?
[ "$rc" = 2 ] || fail "empty text status $rc"
has 'moult feedback'
rc=0
out feedback bug || rc=$?
[ "$rc" = 2 ] || fail "empty bug report status $rc"
has 'https://github.com/papaonlegs/moult/security/advisories/new'
out feedback $' \n'
has 'doesnt_work=%20%0A%0A%0A'
out feedback --anyway yes please || fail 'feedback requires a store or the override swallowed text'
has 'yes please'
[ ! -e "$MOULT_DIR" ] || fail 'feedback created a store'
out feedback feature -- $'-Ä &title=forged# +\n😺'
has 'template=feature.yml'
has 'goal=-%C3%84%20%26title%3Dforged%23%20%2B%0A%F0%9F%98%BA'
has '&title=forged'
case "$(link)" in *'&title=forged'*) fail 'text forged a query field' ;; esac
[ "$(tail -1 "$work/out")" = "$agent" ] || fail 'missing agent handoff'
if [ "$(uname -s)" = Linux ] && command -v script >/dev/null 2>&1; then
    FEEDBACK_TEST_PROGRAM="$moult" script -qec '"$FEEDBACK_TEST_PROGRAM" feedback "A terminal draft"' /dev/null >"$work/out" 2>&1 </dev/null
    has "$base"
    lacks "$agent"
fi
version=$("$moult" --version)
out feedback bug 'A made-up bug'
has 'template=bug.yml'
has 'happened=A%20made-up%20bug'
has "version=${version#moult }"
case "$(uname -s)" in
    Darwin) has "system=macos-arm64" ;;
    Linux) has "system=linux-x86_64" ;;
esac
has 'https://github.com/papaonlegs/moult/security/advisories/new'

out feedback "$secret" || true
has 'key or password'
lacks "$base"
lacks "$secret"
out feedback --anyway "$secret"
has "$base"
has "$secret"
out feedback bug 'https://made-up:fake@invalid.example' || true
has 'key or password'
lacks "$base"
lacks 'fake@'
for text in 'File /home/made-up/pot' 'File /Users/made-up/pot' 'Email clay@example.invalid'; do
    out feedback "$text"
    has 'Warning'
    has "$base"
done
out feedback 'The kettle works'
has 'template=feedback.yml'
has 'doesnt_work=The%20kettle%20works'
saved=$(link)
prefix=${saved%%The%20kettle%20works*}
suffix=${saved#*The%20kettle%20works}
printf -v exact '%*s' "$((8000 - ${#prefix} - ${#suffix}))" ''
exact=${exact// /x}
out feedback "$exact"
[ "$(link | wc -c)" -eq 8001 ] || fail '8,000-byte URL should fit'
out feedback "${exact}x"
[ "$(link)" = "$base" ] || fail 'oversized URL did not fall back'
has 'too long'
has "${exact}x"

out init
out remember --kind fact 'private-note-marker'
out doctor
lacks 'moult feedback'
out get 1
has private-note-marker
out feedback 'The kettle works'
[ "$(link)" = "$saved" ] || fail 'link depends on store'
lacks private-
printf '%s\n' 'broken' >"$MOULT_DIR/store.log"
out doctor || true
has 'moult feedback'
out feedback 'The kettle works'
[ "$(link)" = "$saved" ] || fail 'broken store changed the URL'
lacks private-
out help
has 'feedback'
for shell in bash zsh fish; do
    out completions "$shell"
    has feedback
    has anyway
done

if [ -d "$forms" ]; then
    for kind in feedback feature bug; do
        args=("$kind" 'Made-up example')
        [ "$kind" != feedback ] || args=('Made-up example')
        out feedback "${args[@]}"
        query=$(link)
        query=${query#*\?}
        IFS='&' read -ra fields <<< "$query"
        template=${fields[0]#template=}
        [ "$template" = "$kind.yml" ] && [ -f "$forms/$template" ] || fail "template $kind"
        for field in "${fields[@]:1}"; do
            id=${field%%=*}
            grep -Fqx "    id: $id" "$forms/$template" || fail "$template has no field $id"
        done
    done
    echo 'ok issue form agreement'
else
    echo 'skipped issue form agreement (templates absent)'
fi
# A store with notes: none of them, nor who wrote them and where, is in any draft.
out init || fail 'no store'
out remember --kind fact --key private-key-marker --source private-source-marker 'The private-note-marker is under the kettle.' || fail 'no note'
out search kettle
has 'private-note-marker'
for kind in '' feature bug; do
    # shellcheck disable=SC2086
    out feedback $kind 'The kettle works'
    has "$base"
    lacks 'private-'
done
echo 'ok feedback'
