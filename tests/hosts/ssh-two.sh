#!/usr/bin/env bash
# Each side is run on its own throwaway host. Private keys stay on that host.
set -euo pipefail
unset MOULT_DIR MOULT_PROJECT MOULT_SESSION
role="${1:?server or client}"
server_ip="${2:?server tailnet IP}"
client_ip="${3:?client tailnet IP}"
room="$(mktemp -d)"
if [[ $(id -u) != 0 ]]; then
    elevate=(sudo -n)
else
    elevate=()
fi
as_root() { "${elevate[@]}" "$@"; }
wire_port=22087
exchange_port=22088
account=moult-wire-store
server=
created=
clean() {
    if [[ -n "$server" ]]; then as_root kill "$server" 2>/dev/null || true; fi
    if [[ -n "$created" ]]; then as_root userdel "$account" 2>/dev/null || true; fi
    as_root rm -rf "$room"
}
trap clean EXIT
if [[ "$role" == server ]]; then
    binary="$(realpath "${4:?moult binary}")"
    chmod 755 "$room"
    cp "$binary" "$room/moult"
    chmod 755 "$room/moult"
    as_root useradd -m -d "$room/home" -s /bin/sh "$account"
    created=yes
    as_root install -d -m 755 /run/sshd
    as_root ssh-keygen -q -t ed25519 -N '' -f "$room/host-key"
    python3 tests/hosts/key_exchange.py server "$server_ip" "$client_ip" "$exchange_port" \
        "$room/host-key.pub" "$room/client.pub"
    chmod 644 "$room/client.pub"
    cp tests/hosts/{history,wire}.py "$room/"
    as_root runuser -u "$account" -- "$room/moult" init
    as_root runuser -u "$account" -- python3 "$room/wire.py" register "$room/moult" "$room/client.pub" "$client_ip"
    as_root /usr/sbin/sshd -f /dev/null -p "$wire_port" -h "$room/host-key" \
        -o ListenAddress="$server_ip" -o PidFile="$room/pid" -o UsePAM=yes \
        -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
        -o AuthorizedKeysFile=.ssh/authorized_keys -o StrictModes=yes
    server="$(cat "$room/pid")"
    for _ in $(seq 60); do
        if as_root runuser -u "$account" -- "$room/moult" get 1 2>/dev/null | grep -F 'author: wire-agent'; then
            sleep 3
            exit 0
        fi
        sleep 1
    done
    echo "No note arrived from the other box" >&2
    exit 1
else
    ssh-keygen -q -t ed25519 -N '' -f "$room/client-key"
    python3 tests/hosts/key_exchange.py client "$client_ip" "$server_ip" "$exchange_port" \
        "$room/client-key.pub" "$room/host.pub"
    { printf '[%s]:%s ' "$server_ip" "$wire_port"; cat "$room/host.pub"; } >"$room/known"
    for _ in $(seq 30); do
        if python3 -c 'import socket, sys; socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=1).close()' "$server_ip" "$wire_port"; then
            exec_status=0
            python3 tests/hosts/wire.py client "$room/client-key" "$room/known" "$client_ip" "$wire_port" "$account" "$server_ip" || exec_status=$?
            exit "$exec_status"
        fi
        sleep 1
    done
    echo "The fixture SSH server on the other box could not be reached." >&2
    exit 1
fi
