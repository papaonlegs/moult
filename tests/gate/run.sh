#!/usr/bin/env bash
# tools/gate.sh on made-up programs: an AVX-512 instruction is found wherever it
# stands, and a number in a jump table isn't taken for one. Needs as and ld.
#
#   tests/gate/run.sh
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 2
dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
failed=0 passed=0

# The seven numbers of a table in Moult 0.6.0, of which one reads like AVX-512.
numbers='.byte 0x4b,0xc1,0xff,0xff,0xcd,0xc2,0xff,0xff,0x6c,0xc3,0xff,0xff,0xa2,0xc3,0xff,0xff,0x62,0xc1,0xff,0xff,0x62,0xc1,0xff,0xff,0xbf,0xc3,0xff,0xff'
use() { # the highest index, and the name of the table
    printf 'cmp $%s,%%r8\nja far\nmov %%r8,%%r11\nlea %s(%%rip),%%r9\nmovslq (%%r9,%%r11,4),%%r8\nadd %%r9,%%r8\njmp *%%r8\n' "$1" "$2"
}
program() { # its name, what stands in a function that never runs, what stands behind that
    {
        printf '.globl _start\n.text\n_start: mov $60,%%eax\nxor %%edi,%%edi\nsyscall\nud2\n.p2align 4\nother:\n'
        printf '%s\nfar: ret\n.rept 1200\nnop\n.endr\nud2\n%s\n' "$2" "$3"
        printf '.p2align 4,0xcc\nlast: ret\n'
    } >"$dir/$1.s"
    as -o "$dir/$1.o" "$dir/$1.s" && ld -o "$dir/$1" "$dir/$1.o" || exit 2
}
expect() { # passes or found, name, label
    local said state
    said=$(bash tools/gate.sh "$dir/$2" 2>&1); state=$?
    if { [ "$1" = passes ] && [ $state = 0 ] && grep -q 'gate: PASS' <<<"$said"; } ||
        { [ "$1" = found ] && [ $state = 1 ] && grep -q 'FAIL: [1-9][0-9]* AVX-512' <<<"$said"; }; then
        passed=$((passed + 1))
    else
        failed=$((failed + 1))
        printf 'FAIL %s\n%s\n' "$3" "$said"
    fi
}

real='vaddps %zmm1,%zmm2,%zmm3'
program plain '' ''
program real "$real" ''
program table "$(use 6 table)" "table: $numbers"
program unused '' "table: $numbers"
program short "$(use 3 table)" "table: $numbers"
program behind "$(use 6 table)" "table: $numbers
.globl next
next: $real"
program both "$(use 6 table)
$real" "table: $numbers"
program loose "lea table(%rip),%r9" "table: $numbers"
expect passes plain 'a program without any passes'
expect found real 'a real instruction is found'
expect passes table 'a number in a jump table that the program uses is none'
expect found unused 'the same numbers count where no code uses them as a table'
expect found short 'and behind the end of a shorter table'
expect found behind 'an instruction right behind a table is found'
expect found both 'and one beside a table'
expect found loose 'an address that is only loaded makes no table'
echo; if [ $failed = 0 ]; then echo "PASS: $passed cases"; else echo "FAILED: $failed, and $passed passed"; exit 1; fi
