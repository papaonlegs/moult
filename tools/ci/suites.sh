#!/usr/bin/env bash
# The suites that need only the finished program, a few side by side. Each one's
# whole output is shown if it fails, the lines with the fault first, and its last
# line if it passes.
#
#   tools/ci/suites.sh ./bazel-bin/cli/moult
set -uo pipefail
moult=$(realpath "${1:?usage: suites.sh MOULT}") || exit 2
unset MOULT_DIR MOULT_PROJECT MOULT_SESSION
logs=$(mktemp -d) || exit 2
trap 'rm -rf "$logs"' EXIT

one() {
    local name=$1 began=$SECONDS
    shift
    if timeout -k 10 900 "$@" "$moult" </dev/null >"$logs/$name" 2>&1; then
        touch "$logs/$name.ok"
        echo "ok   $name, $((SECONDS - began)) s: $(tail -n 1 "$logs/$name" | cut -c1-160)"
    else
        echo "FAIL $name, exit $?"
        echo "::group::$name"
        # What failed comes first: it may stand far above the end.
        grep -naE 'FAIL|Error|error:|panic' "$logs/$name" | head -n 40 | cut -c1-400
        echo '-- the whole output'
        head -c 400000 "$logs/$name"
        echo '::endgroup::'
    fi
}

# Read as a whole first, so that no suite can take lines from the list.
mapfile -t suites <<'SUITES'
http python3 tests/hosts/http.py
ends python3 tests/hosts/ends.py
swapped python3 tests/hosts/swapped.py
plugin python3 tests/hosts/plugin.py
goose python3 tests/hosts/goose.py
lists python3 tests/hosts/lists.py
shown python3 tests/hosts/shown.py
terminals python3 tests/hosts/terminals.py
restores python3 tests/hosts/restores.py
briefing python3 tests/hosts/briefing.py
start python3 tests/hosts/start.py
copies python3 tests/hosts/copies.py
suggestions python3 tests/hosts/suggestions.py
edges python3 tests/hosts/edges.py
holds python3 tests/hosts/holds.py
status python3 tests/hosts/status.py
agents-md python3 tests/hosts/agents_md.py
rules python3 tests/hosts/rules.py
standing python3 tests/hosts/standing.py
facts python3 tests/hosts/facts.py
remote python3 tests/hosts/remote.py
sessions python3 tests/hosts/sessions.py
history python3 tests/hosts/history.py
retry python3 tests/hosts/retry.py
disputed python3 tests/hosts/disputed.py
waiting python3 tests/hosts/waiting.py
page python3 tests/hosts/page.py
update python3 tests/hosts/update.py
checks python3 tests/hosts/checks.py
together python3 tests/hosts/together.py
projects bash tests/hosts/projects.sh
upgrade bash tests/hosts/upgrade.sh
given python3 tests/given/run.py
feedback bash tests/feedback/run.sh
install bash tests/install/run.sh
gate bash tools/gate.sh
gate-itself bash tests/gate/run.sh
SUITES
for suite in "${suites[@]}"; do
    read -r name command <<< "$suite"
    while (($(jobs -rp | wc -l) >= 3)); do wait -n; done
    # shellcheck disable=SC2086
    one "$name" $command &
done
wait
# A suite that never ran is a fault too.
passed=$(find "$logs" -name '*.ok' | wc -l)
echo "$passed of ${#suites[@]} suites passed"
((${#suites[@]} > 0 && passed == ${#suites[@]})) && echo PASS
