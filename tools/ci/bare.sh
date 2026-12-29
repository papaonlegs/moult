#!/usr/bin/env bash
# Runs the Linux program in a folder that holds nothing else but /dev/urandom, which
# gives it its random numbers: no libraries, no /etc, no /proc. A program that needs a file of the system fails here. Needs
# the right to chroot (sudo).
#
#   tools/ci/bare.sh ./bazel-bin/cli/moult
set -euo pipefail
program=$(realpath "${1:?usage: bare.sh MOULT}")
root=$(mktemp -d)
trap 'sudo rm -rf "$root"' EXIT
install -m 755 "$program" "$root/moult"
mkdir "$root/dev"
sudo mknod -m 666 "$root/dev/urandom" c 1 9

alone() {
    sudo env -i HOME=/ MOULT_DIR=/store MOULT_SESSION=quiet-heron "$(command -v timeout)" 20 \
        "$(sudo sh -c 'command -v chroot')" "$root" /moult "$@"
}

alone --version
alone init
alone remember --kind fact 'The copper kettle is in the cedar cellar.'
alone search 'cedar kettle' | grep -F 'The copper kettle is in the cedar cellar.'
alone doctor
# Without a credential the server says so and ends. It has loaded all it needs by then.
if alone serve >"$root/serve.txt" 2>&1; then
    echo 'moult serve started without a credential' >&2
    exit 1
fi
grep -F 'no credential yet' "$root/serve.txt"
echo 'ok: it needs nothing but itself and random numbers'
