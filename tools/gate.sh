#!/bin/bash
# The release gate: is this program fit to run on an ordinary x86-64 machine?
#
#   tools/gate.sh ./moult
#
# It fails if the program holds an instruction from a set that many machines
# lack: AVX-512 (any use of a zmm or mask register, or of ymm16-31 and
# xmm16-31), SHA-NI, VAES (AES on ymm registers) or GFNI. Then it runs the
# program's own self-test here. It needs bash and objdump. Nothing in Moult
# needs this script to run.
set -uo pipefail

program="${1:-}"
if [ ! -f "$program" ] || [ ! -x "$program" ]; then
    echo "usage: tools/gate.sh PROGRAM" >&2
    exit 2
fi
case "$program" in */*) ;; *) program="./$program" ;; esac

listing=$(mktemp) || exit 2
trap 'rm -f "$listing"' EXIT
if ! objdump -d --no-show-raw-insn "$program" >"$listing"; then
    echo "gate: FAIL: objdump can't read $program" >&2
    exit 1
fi
# An empty or unreadable listing must not pass for a clean one.
count=$(grep -cE '^ *[0-9a-f]+:' "$listing")
if [ "$count" -lt 1000 ]; then
    echo "gate: FAIL: only $count instructions listed, so the scan shows nothing" >&2
    exit 1
fi

failed=0
scan() { # name, pattern over an instruction
    local found
    found=$(grep -E '^ *[0-9a-f]+:' "$listing" | grep -cE "$2")
    if [ "$found" -gt 0 ]; then
        echo "gate: FAIL: $found $1 instructions, such as:" >&2
        grep -E '^ *[0-9a-f]+:' "$listing" | grep -E "$2" | head -3 >&2
        failed=1
    else
        echo "gate: ok: no $1 in $count instructions"
    fi
}
scan "AVX-512" '%zmm[0-9]|%k[0-7]\b|%[xy]mm(1[6-9]|2[0-9]|3[01])\b'
scan "SHA-NI" '\bsha(1|256)(rnds|nexte|msg)'
scan "VAES" '\bvaes(enc|dec)(last)?\b.*%[yz]mm'
scan "GFNI" '\bv?gf2p8'
if grep -q '(bad)' "$listing"; then
    echo "gate: note: objdump could not name $(grep -c '(bad)' "$listing") instructions" >&2
fi
if [ "$failed" -ne 0 ]; then
    exit 1
fi

if ! "$program" selftest; then
    echo "gate: FAIL: selftest" >&2
    exit 1
fi
echo "gate: PASS"
