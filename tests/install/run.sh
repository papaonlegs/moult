#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo 'usage: tests/install/run.sh PROGRAM' >&2
    exit 2
fi
case "$1" in /*) program=$1 ;; *) program=$PWD/$1 ;; esac
root=$(CDPATH='' cd -- "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d "$root/tests/install/.test.XXXXXXXX")
trap 'chmod u+w "$work/unwritable" 2>/dev/null || :; rm -rf "$work"' 0
trap 'exit 1' HUP INT TERM

export HOME="$work/home" MOULT_DIR="$work/store" MOULT_BIN="$work/bin with spaces"
export MOULT_RELEASE_URL="$work/release"
mkdir "$HOME" "$work/path" "$work/bad" "$work/short" "$work/unwritable"
version=$("$program" --version)
version=${version#moult }
python3 - "$work/mac" <<'PY'
import struct
import sys
with open(sys.argv[1], "wb") as output:
    output.write(struct.pack("<8I", 0xfeedfacf, 0x0100000c, 0, 2, 0, 0, 0, 0))
PY
"$root/tools/pack.sh" --installer "$version" "$program" "$work/mac" "$MOULT_RELEASE_URL"
installer=$MOULT_RELEASE_URL/install.sh
archive=moult-$version-linux-x86_64.tar.gz
printf 'wrong bytes\n' > "$work/bad/$archive"
head -c 40 "$MOULT_RELEASE_URL/$archive" > "$work/short/$archive"
for utility in mkdir mktemp rm tar gzip chmod mv sha256sum cp; do
    ln -s "$(command -v "$utility")" "$work/path/$utility"
done

cat > "$work/path/uname" <<'SH'
#!/bin/sh
case $1 in
    -s) echo Linux ;;
    -m) echo "${TEST_ARCH:-x86_64}" ;;
esac
SH
cat > "$work/path/curl" <<'SH'
#!/bin/sh
[ "$#" = 5 ] && [ "$1" = -fsSL ] && [ "$2" = -o ] && [ "$4" = -- ] || exit 2
cp "$5" "$3"
SH
cat > "$work/path/wget" <<'SH'
#!/bin/sh
[ "$#" = 5 ] && [ "$1" = -q ] && [ "$2" = -O ] && [ "$4" = -- ] || exit 2
echo 'wget used' >&2
cp "$5" "$3"
SH
chmod +x "$work/path/uname" "$work/path/curl" "$work/path/wget"

run() {
    PATH="$work/path" /bin/sh "$installer" > "$work/output" 2>&1
}
reject() {
    if run || ! grep -Fq "$1" "$work/output"; then
        cat "$work/output" >&2
        echo "expected failure containing: $1" >&2
        exit 1
    fi
}

run || { cat "$work/output" >&2; exit 1; }
cmp "$program" "$MOULT_BIN/moult"
grep -Fq 'moult setup' "$work/output"
grep -Fq "Add $MOULT_BIN to PATH" "$work/output"
grep -Fq 'export PATH="$MOULT_BIN:$PATH"' "$work/output"
echo 'ok: install into a path with spaces'

mv "$MOULT_BIN/moult" "$work/first"
printf 'older Moult\n' > "$MOULT_BIN/moult"
ln "$MOULT_BIN/moult" "$work/old-inode"
MOULT_RELEASE_URL="$work/bad" reject 'Checksum mismatch'
MOULT_RELEASE_URL="$work/short" reject 'Checksum mismatch'
cmp "$work/old-inode" "$MOULT_BIN/moult"
echo 'ok: wrong checksum and cut-off archive preserve the old file'

sed '$d' "$installer" | PATH="$work/path" /bin/sh
cmp "$work/old-inode" "$MOULT_BIN/moult"
echo 'ok: cut-off installer does nothing'

rm "$work/path/curl"
run || { cat "$work/output" >&2; exit 1; }
grep -Fq 'wget used' "$work/output"
cmp "$work/first" "$MOULT_BIN/moult"
[ "$(cat "$work/old-inode")" = 'older Moult' ]
echo 'ok: second install uses wget and replaces the old inode'

chmod a-w "$work/unwritable"
if [ "$(id -u)" = 0 ]; then
    # Root can write through mode bits. Force the same staging failure.
    ln -s nobody-here "$work/unwritable/blocked"
    MOULT_BIN="$work/unwritable/blocked" reject 'writable folder'
else
    MOULT_BIN="$work/unwritable" reject 'writable folder'
fi
echo 'ok: unavailable destination'

TEST_ARCH=aarch64 reject 'There are programs for Linux x86-64 and, experimental, for macOS arm64'
echo 'ok: unknown machine'
