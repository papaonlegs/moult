#!/usr/bin/env bash
# library.sh NAME [COMMIT]: proves, builds and tests one of the author's libraries with the verified compiler.
set -euo pipefail

readonly name="${1:?usage: library.sh NAME [COMMIT]}" wanted="${2:-}"
[[ $name =~ ^rattle-[a-z]+$ ]] || { echo "Not a library: $name" >&2; exit 2; }
[[ -z $wanted || $wanted =~ ^[0-9a-f]{40}$ ]] || { echo 'A commit is 40 hex digits.' >&2; exit 2; }
readonly repo="papaonlegs/$name" folder="${RUNNER_TEMP:?}/library"

main=$(gh api "repos/$repo" --jq .default_branch)
commit=${wanted:-$(gh api "repos/$repo/commits/$main" --jq .sha)}
if [[ -n $wanted ]]; then
    heads=$(gh api "repos/$repo/commits/$commit/branches-where-head" --jq length)
    if [[ $heads == 0 ]]; then
        where=$(gh api "repos/$repo/compare/$main...$commit" --jq .status)
        [[ $where == identical || $where == behind ]] ||
            { echo "$commit is neither the head of a branch of $repo nor on $main." >&2; exit 1; }
    fi
fi
unset GH_TOKEN

git init -q "$folder"
git -C "$folder" fetch -q --no-tags --depth 1 "https://github.com/$repo.git" "$commit"
git -C "$folder" checkout -q --detach FETCH_HEAD
test "$(git -C "$folder" rev-parse HEAD)" = "$commit"
echo "$repo at $commit"

export BAZEL_WORKSPACE_DIR="$folder"
bash tools/ci/bazel.sh build
# Bazel says 4 when there is nothing to test: all but rattle-http bring programs of their own instead.
code=0
bash tools/ci/bazel.sh test || code=$?
[[ $code == 0 || $code == 4 ]] || exit "$code"

cd "$folder"
readonly bin="$folder/bazel-bin/tests" work="$RUNNER_TEMP/work"
mkdir -p "$work"
echo "Tests of $name"
case $name in
    rattle-args) python3 tests/diff.py "$bin/diff/diff" ;;
    rattle-crypto) "$bin/vectors/vectors" ;;
    rattle-encoder | rattle-outline | rattle-wordpiece | rattle-words) "$bin/cases/cases" ;;
    rattle-gzip | rattle-tar)
        sh tests/make-fixtures.sh "$work/fixtures"
        "$bin/cases/cases" "$work/fixtures"
        ;;
    rattle-http) [[ $code == 0 ]] ;;
    rattle-journal) "$bin/cases/cases" "$work" ;;
    rattle-mcp) "$bin/selftest/selftest" ;;
    rattle-process)
        export PROCESS_TOOL="$folder/bazel-bin/tool/process_tool"
        python3 tests/test_core_differential.py
        python3 tests/test_live.py
        ;;
    rattle-search)
        "$bin/cases/cases"
        "$bin/cases/cases" --full
        ;;
    rattle-sqlite) python3 tests/difftest.py --dump "$bin/dump/dump" --dbs 300 --fuzz 3000 ;;
    rattle-store)
        "$bin/cases/cases" "$work"
        bash tests/procs/run.sh "$bin/cases/cases"
        ;;
    rattle-time) "$bin/cases/cases" tests/cases/vectors.txt ;;
    rattle-toml)
        "$bin/getters/getters"
        python3 tests/toml_test.py "$bin/runner/runner"
        python3 tests/differential.py "$bin/runner/runner"
        ;;
    *) echo "No tests are named here for $name" >&2; exit 1 ;;
esac
