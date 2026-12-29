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
for step in build test; do
    code=0
    bash tools/ci/bazel.sh "$step" || code=$?
    # Bazel says 4 when there is nothing to test; then the proofs of the build are the check.
    if [[ $step == test && $code == 4 ]]; then
        echo "::warning::$name has no Bazel tests: built and proved only"
        code=0
    fi
    [[ $code == 0 ]] || exit "$code"
done
