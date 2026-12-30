"""Project splits preserve old reads without pulling in new project notes."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading


def run(*words, cwd=None):
    return subprocess.check_output(words, cwd=cwd, text=True, stdin=subprocess.DEVNULL)


def confirm(*words, cwd=None):
    import pty

    pid, terminal = pty.fork()
    if pid == 0:
        if cwd is not None:
            os.chdir(cwd)
        os.execv(words[0], words)
    output = b""
    answered = False
    try:
        while True:
            try:
                chunk = os.read(terminal, 4096)
            except OSError as error:
                if error.errno != 5:
                    raise
                break
            if not chunk:
                break
            output += chunk
            if output.endswith(b"Enter shows the next one: "):
                os.write(terminal, b"\n")
            code = re.search(rb"Type (\d+) to agree:", output)
            if code and not answered:
                os.write(terminal, code[1] + b"\n")
                answered = True
    finally:
        os.close(terminal)
        _, result = os.waitpid(pid, 0)
    assert answered and result == 0, output.decode()


@contextmanager
def replacing(listed):
    """Puts the same list in its own place over and over, as each write of a remote note does."""
    whole, stop = listed.read_bytes(), threading.Event()
    scratch = listed.with_name("scratch")

    def replace():
        while not stop.is_set():
            scratch.write_bytes(whole)
            scratch.chmod(0o600)
            scratch.rename(listed)
    worker = threading.Thread(target=replace)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


def tool(moult, repo, name, arguments):
    def wire(ident, method, params):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if ident is not None:
            message["id"] = ident
        return json.dumps(message) + "\n"

    request = wire(1, "initialize", dict(
        protocolVersion="2025-11-25", capabilities={},
        clientInfo=dict(name="project-test", version="1"),
    ))
    request += wire(None, "notifications/initialized", {})
    request += wire(2, "tools/call", dict(name=name, arguments=arguments))
    completed = subprocess.run(
        [moult, "mcp", "--as", "qwen"], cwd=repo, input=request, text=True,
        capture_output=True, check=True, timeout=10,
    )
    replies = [json.loads(line) for line in completed.stdout.splitlines()]
    reply = next(item for item in replies if item.get("id") == 2)
    result = reply["result"]
    assert not result.get("isError"), result
    return "\n".join(part["text"] for part in result["content"])


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        room = Path(room)
        for key in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_PROJECT_DIR"):
            os.environ.pop(key, None)
        os.environ["MOULT_DIR"] = str(room / "store")
        run(moult, "init")
        first, second = (room / part / "mill" for part in ("one", "two"))
        for index, repo in enumerate((first, second)):
            run("git", "init", "-q", str(repo))
            run("git", "-C", str(repo), "remote", "add", "origin",
                f"https://example.invalid/group/repo{index}")
        confirm(moult, "rule", "--scope", "project:mill",
                "Keep the jade hopper shut.")
        confirm(moult, "deny", "--scope", "project:mill",
                "No blue paint on the mill door.")
        tool(moult, first, "moult_remember", dict(
            text="The hopper handle is copper.", kind="fact", scope="project",
            key="hopper/handle",
        ))
        tool(moult, second, "moult_context", {})
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Keep the jade hopper shut." in start, start
        assert "from before the two were told apart" in start, start
        assert "Moult calls this project mill-2, because another one had the name mill first." in start, start
        next_start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Moult calls this project" not in next_start, next_start
        later = tool(moult, first, "moult_remember", dict(
            text="The hopper handle has a new guard.", kind="fact", scope="project",
        ))
        assert "#" in later
        search = tool(moult, second, "moult_search", dict(query="hopper"))
        assert "copper" in search and "new guard" not in search, search
        assert "from before the two were told apart" in search, search
        state = tool(moult, second, "moult_get", dict(now="hopper/handle"))
        assert "copper" in state, state
        # For one of the two alone it can't be replaced: the other would lose it.
        for scope in ("project:mill-2", "shared"):
            try:
                confirm(moult, "rule", "--scope", scope, "--replaces", "1", "Keep the jade hopper ajar.")
            except AssertionError as why:
                assert "from before two projects of one name were told apart" in str(why), why
            else:
                raise AssertionError(f"a rule for {scope} took the place of one that holds in both")
        assert "Keep the jade hopper shut." in run(moult, "hook", "start", "--as", "qwen", cwd=first)
        listed = room / "store" / "projects"
        whole = listed.read_bytes()
        listed.write_bytes(b"nonsense\n")
        try:
            confirm(moult, "rule", "--scope", "shared", "--replaces", "1", "Keep the jade hopper ajar.")
        except AssertionError as why:
            assert "list of projects can't be read" in str(why), why
        else:
            raise AssertionError("a rule was replaced although nobody can say whose it is")
        listed.write_bytes(whole)
        confirm(moult, "rule", "--scope", "project:mill", "--replaces", "1",
                "Keep the jade hopper open.")
        confirm(moult, "allow", "--scope", "project:mill", "--replaces", "2",
                "Blue paint is allowed this week.")
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Keep the jade hopper shut." in start, start
        assert "Keep the jade hopper open." not in start, start
        assert "No blue paint on the mill door." in start and "Blue paint is allowed this week." not in start, start
        summary = tool(moult, second, "moult_context", {})
        assert "Keep the jade hopper shut." in summary, summary
        assert "Keep the jade hopper open." not in summary, summary
        assert "No blue paint on the mill door." in summary and "Blue paint is allowed this week." not in summary, summary

        confirm(moult, "project", "use", "mill", cwd=second)
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-mill" in start and "session/qwen-mill-2" not in start, start
        assert "Keep the jade hopper open." in start, start
        os.environ["MOULT_PROJECT"] = "forced"
        override = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-forced" in override, override
        os.environ.pop("MOULT_PROJECT")
        confirm(moult, "project", "use", "--auto", cwd=second)
        confirm(moult, "project", "rename", "mill-2", "foundry")
        confirm(moult, "rule", "--scope", "project:foundry", "Wear gloves at the cold forge.")
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-foundry" in start, start
        assert "Keep the jade hopper shut." in start, start
        assert "Wear gloves at the cold forge." in start, start
        as_wren = lambda *args: subprocess.check_output([moult, *args], cwd=second, text=True, stdin=subprocess.DEVNULL, env=os.environ | {"MOULT_SESSION": "wren"})
        remember = lambda scope, key, text: re.search(r"#(\d+)", as_wren("remember", "--kind", "status", "--scope", scope, "--key", key, text))[1]
        red = remember("project:foundry", "pr/2", "The hinge is not oiled.")
        away = remember("project:harbor", "pr/2", "The pier has no rail.")
        confirm(moult, "project", "join", "foundry", "mill")
        green = remember("project:mill", "pr/2", "The hinge is oiled.")
        found = as_wren("search", "--everywhere", "hinge oiled")
        assert f"#{green} " in found and f"#{red} " not in found, found
        assert f"#{red}" in as_wren("get", green), as_wren("get", green)
        found = as_wren("search", "--everywhere", "pier rail")
        assert f"#{away} " in found, found
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-mill" in start, start
        assert "Keep the jade hopper open." in start, start
        assert "Keep the jade hopper shut." not in start, start


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
