#!/bin/sh
# Bazel's host-scoped credential helper can supply HTTP headers without credentials.
set -eu
test "${1:-}" = get
cat >/dev/null
printf '%s\n' '{"headers":{"User-Agent":["moult-ci/1"]}}'
