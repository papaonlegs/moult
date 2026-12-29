"""Server leases and successor rights against a throwaway store."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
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
    match = re.search(r"Remembered as #(\d+)", text)
    assert match is not None, text
    return match[1]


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
            resumed = Session(moult, f"thread-{first}", root)
            again = resumed.tool("moult_get", ids=[int(fact)])
            assert "earlier session" not in again, again
            other = stored(resumed.tool("moult_remember", kind="fact", text="The larch box is full."))
            assert f"author: {seen[first]}\n" in run(moult, "get", other), "a resumed conversation has its name"
            resumed.tool("moult_update", id=int(other), action="withdraw")
            # The same conversation once more, while it is open: another session.
            twice = Session(moult, f"thread-{first}", root)
            other = stored(twice.tool("moult_remember", kind="fact", text="The cedar box is full."))
            assert "author: claude-mill-21\n" in run(moult, "get", other), run(moult, "get", other)
            twice.close()
            resumed.close()
            sessions[first] = successor = Session(moult, "thread-new", root)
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

        os.environ["MOULT_SESSION"] = "fixed-name"
        first = Session(moult, "fixed-thread", root)
        try:
            id_ = stored(first.tool("moult_remember", kind="fact", text="The flax bundle is ready."))
        finally:
            first.close()
        first = Session(moult, "fixed-thread", root)
        successor = Session(moult, "another-thread", root)
        try:
            both = [stored(s.tool("moult_remember", kind="fact", text=f"Flax bundle {n} is dry."))
                    for n, s in enumerate((first, successor))]
            for note in both:
                assert "author: fixed-name\n" in run(moult, "get", note)
            successor.tool("moult_update", id=int(both[0]), action="withdraw", error=True)
            first.tool("moult_update", id=int(id_), action="withdraw")
            id_ = both[0]
            successor.tool("moult_update", id=int(id_), action="withdraw", error=True)
            assert "author: fixed-name" in run(moult, "get", id_)
        finally:
            first.close()
            successor.close()


def clear(moult, root):
    """The ancestor is a test executable named claude, with separate hook IDs."""
    os.environ["MOULT_DIR"] = str(root / "store")
    os.environ["MOULT_PROJECT"] = "mill"
    os.environ.pop("MOULT_SESSION", None)
    os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
    run(moult, "init")
    before = Session(moult, "before-clear", root)
    try:
        id_ = stored(before.tool("moult_remember", kind="fact", text="The rolling pin is ready."))
        hook = subprocess.run(
            [moult, "hook", "start", "--as", "claude"], cwd=root, env=before.env,
            input='{"session_id":"after-clear"}', text=True, capture_output=True,
            check=True, timeout=10,
        )
        assert re.search(r"session/claude-mill[^-]", hook.stdout), hook.stdout
        # The same server goes on, for the new conversation.
        found = before.tool("moult_get", ids=[int(id_)])
        assert "from an earlier session of this name" in found, found
        before.tool("moult_update", id=int(id_), action="withdraw", error=True)
        new = stored(before.tool("moult_remember", kind="fact", text="The rolling pin is oiled."))
        assert "author: claude-mill\n" in run(moult, "get", new), run(moult, "get", new)
        before.tool("moult_update", id=int(new), action="withdraw")
        # A second server of the same process, as after a new connection.
        after = Session(moult, "before-clear", root)
        try:
            shell_env = dict(after.env, MOULT_PROJECT="other")
            wrote = subprocess.run(
                [moult, "remember", "--kind", "fact", "--scope", "project", "The rolling pin is washed."],
                cwd=root, env=shell_env, text=True, capture_output=True, check=True, timeout=10,
            )
            note_id = re.search(r"#(\d+)", wrote.stdout)[1]
            note = run(moult, "get", note_id)
            assert "scope: project:mill" in note and "author: claude-mill-2" in note, note
            assert "author: claude-mill" in run(moult, "get", id_)
            run(moult, "remember", "--kind", "fact", "--scope", "project:other",
                "The rolling pin in the other project is blue.")
            search = subprocess.run(
                [moult, "search", "rolling pin"], cwd=root, env=shell_env, text=True,
                capture_output=True, check=True, timeout=10,
            )
            assert "washed" in search.stdout and "blue" not in search.stdout, search.stdout
            misplaced = subprocess.run(
                [moult, "remember", "--kind", "fact", "--scope", "project:other", "This text should stay out."],
                cwd=root, env=shell_env, text=True, capture_output=True, timeout=10,
            )
            assert misplaced.returncode != 0 and "another project" in misplaced.stderr, misplaced
        finally:
            after.close()
    finally:
        before.close()


def below_claude():
    """Whether this runs somewhere below a program called claude. Moult counts everything
    below one as a single session, and then this test would fail for no fault of Moult's."""
    pid = os.getppid()
    while pid > 1 and Path(f"/proc/{pid}").exists():
        try:
            path = os.readlink(f"/proc/{pid}/exe")
        except OSError:
            path = ""
        if "claude" in path.split("/"):
            return True
        pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    return False


def apart():
    """Runs this file again without that ancestor, waits, and gives its exit code."""
    with tempfile.TemporaryDirectory() as room:
        code = Path(room) / "code"
        start = 'setsid sh -c \'"$@"; echo $? >"$CODE"\' sh "$@" &'
        with subprocess.Popen(["sh", "-c", start, "sh", sys.executable, "-B", *sys.argv], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=dict(os.environ, CODE=str(code)), text=True) as started:
            # The pipe ends when the last program that writes to it does.
            for line in started.stdout:
                print(line, end="", flush=True)
        return int(code.read_text())


if __name__ == "__main__":
    if len(sys.argv) == 2 and below_claude():
        raise SystemExit(apart())
    moult = str(Path(sys.argv[1]).resolve())
    if len(sys.argv) == 3:
        clear(moult, Path(sys.argv[2]))
    else:
        main(moult)
        if not Path("/proc/self/exe").exists():
            print("not run: /clear, because Moult can't follow it without /proc (docs/limits.md)")
            raise SystemExit
        with tempfile.TemporaryDirectory() as room:
            # As npm installs it, and as Claude Code's own installer does.
            for number, name in enumerate(("claude", "claude/versions/2.1.358")):
                executable = Path(room) / str(number) / name
                executable.parent.mkdir(parents=True)
                shutil.copy2(sys.executable, executable)
                work = Path(room) / f"work-{number}"
                work.mkdir()
                subprocess.run([str(executable), __file__, moult, str(work)], check=True, timeout=30)
