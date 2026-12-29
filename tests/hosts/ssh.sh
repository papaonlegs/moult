#!/usr/bin/env bash
# Run on a throwaway Linux box with root or passwordless sudo and stock OpenSSH.
set -euo pipefail
unset MOULT_DIR MOULT_PROJECT MOULT_SESSION
binary="$(realpath "${1:?moult binary}")"
room="$(mktemp -d)"
account=moult-test-store
agent=moult-test-agent
source="$(tailscale ip -4)"
port=22087
if [[ $(id -u) != 0 ]]; then
    elevate=(sudo -n)
else
    elevate=()
fi
as_root() { "${elevate[@]}" "$@"; }
as_user() { local account_name=$1; shift; as_root runuser -u "$account_name" -- "$@"; }
server=
clean() {
    if [[ -n "$server" ]]; then as_root kill "$server" 2>/dev/null || true; fi
    as_root userdel "$agent" 2>/dev/null || true
    as_root userdel "$account" 2>/dev/null || true
    as_root rm -rf "$room"
}
trap clean EXIT
if id "$account" >/dev/null 2>&1 || id "$agent" >/dev/null 2>&1; then
    trap - EXIT
    rmdir "$room"
    echo "Throwaway account names are already in use." >&2
    exit 1
fi

chmod 755 "$room"
cp "$binary" "$room/moult"
chmod 755 "$room/moult"
as_root useradd -m -d "$room/server" -s /bin/sh "$account"
as_root useradd -m -d "$room/client" -s /bin/sh "$agent"
as_root install -d -m 755 /run/sshd
as_root ssh-keygen -q -t ed25519 -N '' -f "$room/host-key"
as_user "$agent" ssh-keygen -q -t ed25519 -N '' -f "$room/client/key"
as_root cp "$room/client/key.pub" "$room/client.pub"
as_root chmod 644 "$room/client.pub"
as_root /usr/sbin/sshd -f /dev/null -p "$port" -h "$room/host-key" \
    -E "$room/sshd.log" -o LogLevel=VERBOSE \
    -o ListenAddress="$source" -o PidFile="$room/pid" -o UsePAM=yes \
    -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
    -o AuthorizedKeysFile=.ssh/authorized_keys -o StrictModes=yes
server="$(cat "$room/pid")"

as_user "$account" "$room/moult" init
as_root cp tests/hosts/{history,wire}.py "$room/"
as_user "$account" python3 "$room/wire.py" register "$room/moult" "$room/client.pub" "$source"
as_root sh -c 'printf "[%s]:%s " "$1" "$2"; cat "$3"' sh "$source" "$port" "$room/host-key.pub" >"$room/known"
if ! as_user "$agent" python3 "$room/wire.py" client "$room/client/key" "$room/known" "$source" "$port" "$account" "$source"; then
    as_root tail -20 "$room/sshd.log"
    exit 1
fi
as_user "$account" "$room/moult" get 1 | grep -F 'author: wire-agent'
