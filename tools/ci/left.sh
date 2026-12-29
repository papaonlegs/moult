#!/bin/bash
# left.sh MOULT PAIRS SECONDS: two tests on two processors with a busy loop beside them, PAIRS times side by side
n=$(nproc); here=$(cd "$(dirname "$0")/../.." && pwd)
for p in $(seq 1 "$2"); do c=$(( (p-1)*2 % n )); cpus=$c,$(( (c+1) % n ))
 for k in 1 2; do taskset -c $cpus python3 -B "$here/tests/hosts/left.py" "$1" "$3" "p$p.$k" & done
 taskset -c $cpus timeout $(( $3 + 30 )) sh -c 'while :; do :; done' &
done; wait
