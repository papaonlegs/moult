"""Compare 50 warm prompt-hook launches on the same 5,000-note store."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time


def main(old, new):
    old, new = map(os.path.abspath, (old, new))
    with tempfile.TemporaryDirectory() as root:
        store = Path(root) / "store"
        env = {**os.environ, "MOULT_DIR": str(store), "MOULT_SESSION": "benchmark"}

        def cli(program, *args):
            return subprocess.run([program, *args], env=env, input="", text=True,
                                  check=True, stdout=subprocess.PIPE).stdout

        cli(old, "init")
        env["MOULT_SESSION"] = "writer"
        with subprocess.Popen([old, "mcp"], env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as peer:
            def send(method, params=None, request=None):
                msg = {"jsonrpc": "2.0", "method": method}
                if params is not None:
                    msg["params"] = params
                if request is not None:
                    msg["id"] = request
                peer.stdin.write(json.dumps(msg) + "\n")
                peer.stdin.flush()
                if request is not None:
                    return json.loads(peer.stdout.readline())["result"]
                return None

            send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                "clientInfo": {"name": "benchmark", "version": "1"}}, 1)
            send("notifications/initialized")
            for first in range(1, 5001, 20):
                drafts = [{"kind": "log", "text": f"Fictitious benchmark item {n}."}
                          for n in range(first, first + 20)]
                result = send("tools/call", {"name": "moult_remember",
                                             "arguments": {**drafts[0], "more": drafts[1:]}}, first + 1)
                assert not result.get("isError"), result
                assert f"Remembered as #{first + 19}" in result["content"][0]["text"], result
            peer.stdin.close()
        env["MOULT_SESSION"] = "benchmark"
        # Create the same 500-id list for both measurements. 0.3.1 ignores it.
        cli(new, "list", "--limit", "501")
        cli(new, "get", "4500")
        given, = (store / "seen").glob("*.given")
        assert len(set(given.read_text().splitlines())) == 500
        for name, program in (("0.3.1", old), ("open4", new)):
            cli(program, "hook", "start")
            assert cli(program, "hook", "prompt") == ""
            samples = []
            for _ in range(50):
                start = time.perf_counter_ns()
                out = cli(program, "hook", "prompt")
                samples.append(time.perf_counter_ns() - start)
                assert out == "", out
            print(f"{name}: median {statistics.median(samples) / 1_000_000:.3f} ms (50 calls)")


if __name__ == "__main__":
    main(*sys.argv[1:])
