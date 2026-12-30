#!/usr/bin/env bash
# `make` as root: a user of its own that is WSL's default one, as after an ordinary
# installation. WSL gives the Windows drives to that user, from the next start on.
# `check`: whether it is so. Only on a machine that is thrown away.
set -euo pipefail
case "${1:?make or check}" in
    make) useradd -m -s /bin/bash tester; printf '[user]\ndefault=tester\n' >> /etc/wsl.conf ;;
    check)
        echo "user $(id -un), $(id -u); /mnt/c: $(findmnt -no OPTIONS /mnt/c)"
        [ "$(id -un)" = tester ] && [ "$(stat -c %u /mnt/c)" = "$(id -u)" ] ;;
    *) echo 'make or check' >&2; exit 2 ;;
esac
