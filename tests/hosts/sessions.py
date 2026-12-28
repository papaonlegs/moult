"""Server leases and successor rights against a throwaway store."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from history import run


class Session:
    def __init__(self, moult, conversation, cwd):
        self.next_id = 1
        self.env = dict(os.environ, CLAUDE_CODE_SESSION_ID=conversation)
        self.process = subprocess.Popen(
            [moult, "mcp", "--as", "claude"], cwd=cwd, env=self.env, text=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.send("initialize", dict(
            protocolVersion="2025-11-25", capabilities={},
            clientInfo=dict(name="session-test", version="1"),
        ))
        self.send("notifications/initialized", {}, notify=True)

    def send(self, method, params, notify=False):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            message["id"] = self.next_id
            self.next_id += 1
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        if notify:
            return None
        reply = self.process.stdout.readline()
        assert reply, self.process.stderr.read()
        return json.loads(reply)["result"]

    def tool(self, tool_name, error=False, **arguments):
        result = self.send("tools/call", dict(name=tool_name, arguments=arguments))
        assert bool(result.get("isError")) == error, result
        return "\n".join(part["text"] for part in result["content"])

    def close(self, crashed=False):
        if crashed:
            self.process.kill()
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()


def stored(text):
    return re.search(r"Remembered as #(\d+)", text)[1]


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room)
        os.environ["MOULT_DIR"] = str(root / "store")
        os.environ["MOULT_PROJECT"] = "mill"
        os.environ.pop("MOULT_SESSION", None)
        run(moult, "init")
        first_hook = subprocess.run(
            [moult, "hook", "start", "--as", "claude"], cwd=root,
            env=dict(os.environ, CLAUDE_CODE_SESSION_ID="thread-0"),
            input='{"session_id":"thread-0"}', text=True, capture_output=True, check=True, timeout=10,
        )
        assert "session/claude-mill" in first_hook.stdout, first_hook.stdout
        with ThreadPoolExecutor(max_workers=20) as pool:
            sessions = list(pool.map(lambda n: Session(moult, f"thread-{n}", root), range(20)))
        try:
            seen = []
            for number, session in enumerate(sessions):
                id_ = stored(session.tool("moult_remember", kind="fact", text=f"This is spool {number}."))
                note = run(moult, "get", id_)
                seen.append(re.search(r"author: ([^\n]+)", note)[1])
                start = subprocess.run(
                    [moult, "hook", "start", "--as", "claude"], cwd=root, env=session.env,
                    input=json.dumps({"session_id": f"thread-{number}"}), text=True,
                    capture_output=True, check=True, timeout=10,
                )
                assert f"session/{seen[-1]}" in start.stdout, start.stdout
            assert len(set(seen)) == 20, seen
            first = seen.index("claude-mill")
            previous = sessions[first]
            fact = stored(previous.tool("moult_remember", kind="fact", text="The pine box is full."))
            permission = stored(previous.tool("moult_remember", kind="permission",
                                              text="One cut is allowed.", quote="You may make one cut."))
            previous.close(crashed=True)
            sessions[first] = successor = Session(moult, f"thread-{first}", root)
            earlier = successor.tool("moult_get", ids=[int(fact)])
            assert "from an earlier session of this name" in earlier, earlier
            successor.tool("moult_update", id=int(fact), action="withdraw", error=True)
            successor.tool("moult_update", id=int(permission), action="used", error=True)
            status = stored(successor.tool("moult_remember", kind="status", key=f"session/{seen[first]}",
                                           text="The pine box is empty."))
            assert f"author: {seen[first]}" in run(moult, "get", status)
        finally:
            for session in sessions:
                session.close()


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
