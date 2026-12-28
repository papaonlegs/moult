"""A live OpenSSH transport check from a distinct throwaway account."""
import json
from pathlib import Path
import subprocess
import sys

from history import confirm


def main():
    mode, *args = sys.argv[1:]
    if mode == "register":
        moult, public, address = args
        confirm(str(Path(moult).resolve()), "remote", "add", "wire-agent", public,
                "--from", address, "--project", "workshop")
        return
    key, known, address, port, account, *host = args
    host = host[0] if host else "127.0.0.1"
    client = ["ssh", "-T", "-oBatchMode=yes", "-oIdentitiesOnly=yes",
              "-oConnectTimeout=4", "-oServerAliveInterval=3", "-oServerAliveCountMax=2",
              "-oStrictHostKeyChecking=yes", f"-oUserKnownHostsFile={known}",
              "-i", key, "-b", address, "-p", port, f"{account}@{host}"]
    packets = [
        dict(jsonrpc="2.0", id=1, method="initialize",
             params=dict(protocolVersion="2025-11-25", capabilities={},
                         clientInfo=dict(name="ssh-wire-test", version="1"))),
        dict(jsonrpc="2.0", method="notifications/initialized", params={}),
        dict(jsonrpc="2.0", id=2, method="tools/call",
             params=dict(name="moult_remember", arguments=dict(
                 kind="fact", scope="project", text="The coir basket is full."))),
    ]
    request = "".join(json.dumps(packet) + "\n" for packet in packets)
    result = subprocess.run(client + ["mcp"], input=request, text=True,
                            capture_output=True, timeout=18)
    assert result.returncode == 0 and "Remembered as #1" in result.stdout, result
    result = subprocess.run(client + ["hook", "claude", "start"], input="", text=True,
                            capture_output=True, timeout=18)
    assert result.returncode == 0 and "session/wire-agent" in result.stdout, result
    unsupported = subprocess.run(client + ["unknown"], input="", text=True,
                                 capture_output=True, timeout=18)
    assert unsupported.returncode != 0 and not unsupported.stdout, unsupported


if __name__ == "__main__":
    main()
