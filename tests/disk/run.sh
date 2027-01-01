#!/bin/bash
# A full disk, a folder that can't be written, and a writer that is stopped
# while it holds the lock.
#
#   tests/disk/run.sh ./moult ./kill        needs sudo, for a small filesystem
set -u
moult=$(realpath "${1:?which program?}"); kill=$(realpath "${2:?and the kill program?}")
dir=$(mktemp -d) || exit 2
mkdir "$dir/small"; sudo mount -t tmpfs -o size=3m,uid="$(id -u)" tmpfs "$dir/small" || exit 2
trap 'sudo umount -q "$dir/stick"; sudo umount "$dir/small"; rm -rf "$dir"' EXIT
passed=0; failed=0
check() { local label=$1; shift; if "$@" >/dev/null 2>&1; then passed=$((passed + 1)); echo "ok   $label"; else failed=$((failed + 1)); echo "FAIL $label"; fi; }
says() { local want=$1; shift; "$@" 2>&1 </dev/null | grep -qiE -- "$want"; }

export MOULT_DIR=$dir/small/store MOULT_SESSION=quiet-heron
"$moult" init
stored=0; long=$(head -c 6000 /dev/zero | tr '\0' 'm')
for n in $(seq 2000); do
    if out=$("$moult" remember --kind fact "note $n $long" 2>&1); then stored=$((stored + 1)); else break; fi
done
echo "     $stored notes fit; then: $out"
check "a full disk refuses a note, and says why" grep -qiE "space|full|storage" <<<"$out"
check "after a hundred or more that fit" test "$stored" -gt 100
check "nothing that was stored is lost" says "^$stored notes" "$moult" check
check "and searching still works" says "#1 fact" "$moult" search "note 1"
before=$("$moult" check)
for n in 1 2 3 4 5; do "$moult" remember --kind fact "again $long" >/dev/null 2>&1; done
check "refused again and again, the store stays the same" test "$("$moult" check)" = "$before"
check "a hook gives the rules or says loudly that it can't" says "moult_context" "$moult" hook start
cp -r "$MOULT_DIR" "$dir/big"; export MOULT_DIR=$dir/big
check "moved to a larger disk, it takes notes again" says "^#$((stored + 1))$" "$moult" remember --kind fact "It goes on."

chmod -R a-w "$dir/big"
if [ "$(id -u)" != 0 ]; then
    check "a folder that can't be written refuses a note" says "permission|read.only|written" "$moult" remember --kind fact Moss
    check "and answers a search, or says why not" says "#1 fact|permission|read.only|written" "$moult" search "note 1"
fi
chmod -R u+w "$dir/big"

# A drive in a format of Windows keeps no Linux permissions. If it belongs to another
# account the order to close a folder is refused; if it is one's own, nothing happens.
head -c 16M /dev/zero >"$dir/stick.img"; mkdir "$dir/stick"
stick() { sudo mount -o "loop,$1" "$dir/stick.img" "$dir/stick"; }
if mkfs.vfat "$dir/stick.img" >/dev/null && stick uid=0,umask=000; then
    check "no store is made where the folder can't be closed, and it says why" says "close that folder to others" "$moult" init --dir "$dir/stick/store"
    check "nor a backup" says "close that folder to others" env MOULT_DIR="$dir/big" "$moult" backup "$dir/stick/copy"
    check "and no empty folder stays" test -z "$(ls -A "$dir/stick")"
    sudo umount "$dir/stick"; stick "uid=$(id -u),umask=022"
    check "where the order is taken and nothing happens, init says so" says "MAY BE ABLE TO READ" "$moult" init --dir "$dir/stick/store"
    check "and doctor" says "MAY BE ABLE TO READ" "$moult" doctor --dir "$dir/stick/store"
    mkdir "$dir/stick/store.guards"
    check "and of the guards' folder too" says "MAY BE ABLE TO READ THE LIST OF GUARDS" "$moult" doctor --dir "$dir/stick/store"
    check "also with a slash after the store's name" says "MAY BE ABLE TO READ THE LIST OF GUARDS" "$moult" doctor --dir "$dir/stick/store/"
    check "and it holds notes" says "^#1$" "$moult" remember --dir "$dir/stick/store" --kind fact "The kettle is copper."
    sudo umount "$dir/stick"
else
    check "control: a drive to try it on" false
fi

"$kill" init "$dir/held" || exit 2
"$kill" write "$dir/held" one 100000 >"$dir/log" 2>&1 & pid=$!
export MOULT_DIR=$dir/held
# A writer takes the lock first and then writes its number into the file, which is empty for a
# moment in between. Stopped just then it can't be named, so that one is tried again.
for try in 1 2 3 4 5; do
    busy=0; named=
    for _ in $(seq 40); do
        sleep 0.1; command kill -STOP $pid
        start=$(date +%s%N); out=$("$moult" remember --kind fact "While another is stopped." 2>&1); rc=$?
        took=$((($(date +%s%N) - start) / 1000000)); named=$(cat "$dir/held/store.lock"); command kill -CONT $pid
        if [ $rc != 0 ]; then busy=1; break; fi
    done
    echo "     try $try: $out, after $took ms; store.lock has \"$named\", the writer is $pid"
    if [ $busy = 0 ] || [ "$named" = "$pid" ]; then break; fi
done
check "control: a writer was stopped while it had the lock" test $busy = 1
check "control: its number stands in the lock file" test "$named" = "$pid"
check "then the next one says that the store is busy" grep -qi "busy" <<<"$out"
check "and by whom" grep -q "$pid" <<<"$out"
check "after 4 to 8 seconds" test "$took" -ge 4000 -a "$took" -le 8000
check "and once it goes on, a note is stored" "$moult" remember --kind fact "After that."
command kill -9 $pid; wait $pid 2>/dev/null
echo; if [ $failed = 0 ]; then echo "PASS: $passed cases"; else echo "FAILED: $failed, and $passed passed"; exit 1; fi
