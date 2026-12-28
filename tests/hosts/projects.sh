#!/usr/bin/env bash
set -euo pipefail

moult="$(realpath "${1:-bazel-bin/cli/moult}")"
room="$(mktemp -d)"
trap 'rm -rf "$room"' EXIT
unset MOULT_PROJECT MOULT_SESSION CLAUDE_PROJECT_DIR
export MOULT_DIR="$room/store"
"$moult" init >/dev/null

git -c init.defaultBranch=main init -q "$room/first/mill"
git -C "$room/first/mill" remote add origin 'https://test-user@example.invalid/team/one.git'
git -C "$room/first/mill" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -qm start
git -C "$room/first/mill" worktree add -q --detach "$room/worktree"
git -c init.defaultBranch=main init -q "$room/second/mill"
git -C "$room/second/mill" remote add origin 'git@example.invalid:team/two.git'
git -c init.defaultBranch=main init -q "$room/elsewhere/renamed"
git -C "$room/elsewhere/renamed" remote add origin 'ssh://git@example.invalid/team/one.git'
git -c init.defaultBranch=main init -q "$room/scp/clone"
git -C "$room/scp/clone" remote add origin 'another-login@example.invalid:team/one.git'
git -c init.defaultBranch=main init -q "$room/local/wheel"
git -C "$room/local/wheel" -c user.name=Test -c user.email=test@example.invalid commit --allow-empty -qm start
git -C "$room/local/wheel" worktree add -q --detach "$room/local-worktree"

session_at() {
    (cd "$1" && "$moult" hook start --as qwen)
}
expect_session() {
    local result
    result="$(session_at "$1")"
    if [[ "$result" != *"session/$2"* ]]; then
        printf 'Expected %s in hook for %s, got:\n%s\n' "$2" "$1" "$result" >&2
        return 1
    fi
}

expect_session "$room/first/mill" qwen-mill
expect_session "$room/second/mill" qwen-mill-2
expect_session "$room/worktree" qwen-mill
expect_session "$room/elsewhere/renamed" qwen-mill
expect_session "$room/scp/clone" qwen-mill
expect_session "$room/local/wheel" qwen-wheel
expect_session "$room/local-worktree" qwen-wheel
MOULT_PROJECT=chosen expect_session "$room/second/mill" qwen-chosen

listing="$("$moult" project)"
[[ "$listing" == *mill* && "$listing" == *mill-2* ]]
[[ "$listing" != *example.invalid* && "$listing" != *test-user* ]]

if (cd "$room/second/mill" && "$moult" project use mill </dev/null); then
    echo "Project override was accepted without a terminal" >&2
    exit 1
fi
