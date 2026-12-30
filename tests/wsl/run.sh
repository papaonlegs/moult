#!/usr/bin/env bash
# Moult in WSL: what could differ there, with the store in the folder given.
#
#   tests/wsl/run.sh ./moult /home/me/try        on the disk of the Linux system
#   tests/wsl/run.sh ./moult /mnt/c/try          on a Windows drive
#
# It also runs on any Linux, as a control. Made-up notes only. The folder must be new.
set -uo pipefail
moult=$(realpath "${1:?which program?}"); room=${2:?a new folder}
here=$(cd "$(dirname "$0")/../.." && pwd)
mkdir "$room" || exit 2
trap 'rm -rf "$room"' EXIT
unset MOULT_DIR MOULT_PROJECT MOULT_SESSION
failed=0
check() { local label=$1; shift; if "$@" >"$room/said" 2>&1; then echo "ok   $label"; else echo "FAIL $label"; head -c 2000 "$room/said"; failed=$((failed + 1)); fi; }

echo "     system: $(uname -r); disk: $(stat -f -c %T "$room"), $(findmnt -no OPTIONS -T "$room" | cut -c1-200)"
# What Moult asks of the folder of a store: to keep others out.
mkdir "$room/mode"; chmod 700 "$room/mode"; echo "     chmod 700 here: exit $?, and the folder has $(stat -c '%a, owner %u' "$room/mode"); this is user $(id -u)"
export MOULT_DIR=$room/store HOME=$room/home TMPDIR=$room/tmp
mkdir "$HOME" "$TMPDIR"
check "a new store" "$moult" init
check "the program tests itself" "$moult" selftest

# Two writers at once: every note has to be there, each with a number of its own.
many() { local n; for n in $(seq 100); do MOULT_SESSION=$1 "$moult" remember --kind fact "Lantern $1 $n hangs in the boathouse." || echo "refused $1 $n"; done; }
many quiet-heron >"$room/one" 2>&1 & one=$!
many amber-otter >"$room/two" 2>&1 & two=$!
wait $one $two
numbers=$(cat "$room/one" "$room/two" | grep -oE '^#[0-9]+$' | sort -u | wc -l)
echo "     two writers: $numbers of 200 stored, $(cat "$room/one" "$room/two" | grep -c refused) refused"
check "two writers at once: 200 notes, 200 numbers" test "$numbers" = 200
check "the store checks out afterwards" "$moult" check
check "a note is found again" bash -c '"$1" search "lantern amber-otter 100" | grep -q "Lantern amber-otter 100 "' - "$moult"

# Not a check: a Windows drive keeps no Linux permissions unless it is set up to.
echo "     permissions of the store: folder $(stat -c %a "$MOULT_DIR"), files $(find "$MOULT_DIR" -type f -exec stat -c %a {} + | sort | uniq -c | tr -s ' \n' ' ')"
"$moult" doctor >"$room/doctor" 2>&1; echo "     doctor, exit $?:"; sed 's/^/       /' "$room/doctor" | head -n 30

unset MOULT_DIR
for suite in "bash tests/terminal/run.sh" "python3 tests/hosts/sessions.py" "python3 tests/hosts/standing.py" "bash tests/setup/run.sh"; do
    began=$SECONDS
    # shellcheck disable=SC2086
    (cd "$here" && timeout -k 10 150 $suite "$moult") </dev/null >"$room/suite" 2>&1; ended=$?
    if [ $ended = 0 ]; then echo "ok   $suite, $((SECONDS - began)) s: $(tail -n 1 "$room/suite" | cut -c1-120)"
    else echo "FAIL $suite, exit $ended"; grep -aE 'FAIL|Error' "$room/suite" | head -n 20 | cut -c1-300; tail -n 5 "$room/suite" | cut -c1-300; failed=$((failed + 1)); fi
done
if [ $failed = 0 ]; then echo PASS; else echo "$failed failed"; exit 1; fi
