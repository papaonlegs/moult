#!/usr/bin/env bash
set -euo pipefail

# The source build needs more disk and memory than the final compiler does.
# Use the runner's /mnt mount for both stages and swap.
df -h / /mnt "$RUNNER_TEMP"
sudo mkdir -p /mnt/moult-bootstrap
sudo chown "$(id -u):$(id -g)" /mnt/moult-bootstrap
work=$(mktemp -d /mnt/moult-bootstrap/run.XXXXXXXX)
swap=$work/swap
cleanup() {
    if [[ -f "$swap" ]]; then
        sudo swapoff "$swap" 2>/dev/null || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
sudo fallocate -l 24G "$swap"
sudo chmod 600 "$swap"
sudo mkswap "$swap"
sudo swapon "$swap"
free -h

# APT verifies the package against its signed package index.
sudo apt-get update -qq
sudo apt-get install -y -qq musl-tools

export RATTLE_SOURCE_DIR="$work/rattle"
bash tools/ci/rattle.sh source
bash tools/ci/rattle.sh compile
install -D "$RATTLE_SOURCE_DIR/rattle/build/rattle" "$RUNNER_TEMP/rattle/rattle/build/rattle"
