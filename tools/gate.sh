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

# Between the functions stand jump tables, which are numbers and no code, and now and
# then one reads like an instruction. A place counts as such a table only if the
# program itself uses it so: `cmp $N` and `ja`, then `lea TABLE`, `movslq
# (TABLE,INDEX,4)` and `jmp *`. The table is then N+1 numbers of four bytes.
tables=$(awk '
    function value(hex,    i, out) {
        out = 0
        for (i = 1; i <= length(hex); i++) out = out * 16 + index("0123456789abcdef", substr(hex, i, 1)) - 1
        return out
    }
    $2 == "cmp" && match($3, /^\$0x[0-9a-f]+,/) { most = substr($3, 4, RLENGTH - 4); compared = NR; next }
    $2 == "ja" && compared == NR - 1 { bound = most; bounded = NR; next }
    $2 == "lea" && /\(%rip\),%r[a-z0-9]+ +# [0-9a-f]+ / && bounded && NR - bounded <= 6 {
        base = $3; sub(/.*,/, "", base); at = $5; last = bound; loaded = NR; bounded = 0; next
    }
    $2 == "movslq" && loaded && NR - loaded <= 3 && index($3, "(" base ",") == 1 && $3 ~ /,4\),/ { indexed = NR; loaded = 0; next }
    $2 == "jmp" && indexed && NR - indexed <= 3 && $3 ~ /^\*%r/ { print value(at), value(at) + 4 * (value(last) + 1); indexed = 0; next }
    $2 ~ /^(j|call|ret)/ { bounded = 0; loaded = 0; indexed = 0 }
' "$listing")

# Leaves out the lines that begin inside of such a table.
code_only() {
    local line at from to
    while IFS= read -r line; do
        at=$((16#$(sed -E 's/^ *([0-9a-f]+):.*/\1/' <<<"$line")))
        while read -r from to; do
            if [ -n "$from" ] && [ "$at" -ge "$from" ] && [ "$at" -lt "$to" ]; then
                echo "gate: note: a number in a jump table, no instruction: $line" >&2
                continue 2
            fi
        done <<<"$tables"
        printf '%s\n' "$line"
    done
}

failed=0
scan() { # name, pattern over an instruction
    local lines found
    lines=$(grep -E '^ *[0-9a-f]+:' "$listing" | grep -E "$2" | code_only)
    found=$(grep -c . <<<"$lines")
    if [ "$found" -gt 0 ]; then
        echo "gate: FAIL: $found $1 instructions, such as:" >&2
        head -3 <<<"$lines" >&2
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
