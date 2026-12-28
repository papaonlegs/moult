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
    if timeout -k 10 900 "$@" "$moult" >"$logs/$name" 2>&1; then
        echo "ok   $name, $((SECONDS - began)) s: $(tail -n 1 "$logs/$name" | cut -c1-160)"
    else
        echo "FAIL $name, exit $?"
        echo "::group::$name"
        # What failed comes first: it may stand far above the end.
        grep -naE 'FAIL|Error|error:|panic' "$logs/$name" | head -n 40 | cut -c1-400
        echo '-- the whole output'
        head -c 400000 "$logs/$name"
        echo '::endgroup::'
        touch "$logs/failed"
    fi
}

while read -r name command; do
    while (($(jobs -rp | wc -l) >= 3)); do wait -n; done
    # shellcheck disable=SC2086
    one "$name" $command &
done <<'SUITES'
http python3 tests/hosts/http.py
rules python3 tests/hosts/rules.py
facts python3 tests/hosts/facts.py
remote python3 tests/hosts/remote.py
sessions python3 tests/hosts/sessions.py
history python3 tests/hosts/history.py
retry python3 tests/hosts/retry.py
projects bash tests/hosts/projects.sh
upgrade bash tests/hosts/upgrade.sh
given python3 tests/given/run.py
feedback bash tests/feedback/run.sh
install bash tests/install/run.sh
gate bash tools/gate.sh
SUITES
wait
[[ ! -e $logs/failed ]] && echo PASS
