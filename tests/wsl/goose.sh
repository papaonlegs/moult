#!/usr/bin/env bash
# Goose in WSL with Moult's hooks: `packages` as root, then `try` as the user.
# Only on a machine that is thrown away.
set -euo pipefail
case "${1:?packages or try}" in
    packages) apt-get update -qq; apt-get install -y -qq bzip2 curl libgomp1 libxcb1 python3 >/dev/null ;;
    try)
        export PATH="$HOME/.local/bin:$PATH" GOOSE_VERSION=v1.64.0
        curl -fsSL https://github.com/aaif-goose/goose/releases/download/stable/download_cli.sh |
            CONFIGURE=false GOOSE_BIN_DIR="$HOME/.local/bin" bash
        python3 -B tests/programs/run.py "$HOME/bin/moult" goose ;;
    *) echo 'packages or try' >&2; exit 2 ;;
esac
