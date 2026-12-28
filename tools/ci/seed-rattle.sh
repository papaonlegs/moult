#!/usr/bin/env bash
set -euo pipefail

# `first` leaves the result of stage 1 for the next job's cache. Without it, the build goes to the end.
readonly part="${1:-compile}"

# The source build needs more disk and memory than the final compiler does.
# Use the runner's /mnt mount for both stages and swap.
df -h / /mnt "$RUNNER_TEMP"
sudo mkdir -p /mnt/moult-bootstrap
sudo chown "$(id -u):$(id -g)" /mnt/moult-bootstrap
work=/mnt/moult-bootstrap/run  # the same in both jobs: files of stage 1 may name it
mkdir -p "$work"
swap=$work/swap
cleanup() {
    if [[ -f "$swap" ]]; then
        sudo swapoff "$swap" 2>/dev/null || true
    fi
    rm -f "$swap"
    [[ $part == first ]] || rm -rf "$work"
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
bash tools/ci/rattle.sh "$part"
[[ $part == compile ]] || exit 0
install -D "$RATTLE_SOURCE_DIR/rattle/build/rattle" "$RUNNER_TEMP/rattle/rattle/build/rattle"
