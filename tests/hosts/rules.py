"""No session starts without the user's rules, whatever is busy or broken.

Usage: python3 rules.py MOULT   (a throwaway store; no model)
"""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import subprocess
import sys
import tempfile
import time

RULE = "Never move the copper kettle."
OWN = "In the mill, oil the big gear first."


def typed(moult, *args):
    """Types the code that the program asks for at a terminal of its own."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(moult, [moult, *args])
    out, sent, end = b"", False, time.monotonic() + 15
    while time.monotonic() < end:
        if not select.select([fd], [], [], 0.2)[0]:
            continue
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        out += data
        code = re.search(rb"Type (\S+) to agree:", out)
        if code and not sent:
            os.write(fd, code[1] + b"\n")
            sent = True
    os.close(fd)
    assert os.waitpid(pid, 0)[1] == 0, out.decode(errors="replace")


def hook(moult, which, folder, thread, **data):
    data["session_id"] = thread
    begin = time.monotonic()
    done = subprocess.run([moult, "hook", which, "--as", "claude"], cwd=folder, input=json.dumps(data), text=True,
                          capture_output=True, timeout=20, env=dict(os.environ, CLAUDE_CODE_SESSION_ID=thread))
    assert done.returncode == 0, done.stderr
    return done.stdout, time.monotonic() - begin


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room).resolve()
        for name in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_PROJECT_DIR"):
            os.environ.pop(name, None)
        store = root / "store"
        os.environ["MOULT_DIR"] = str(store)
        mill, other = root / "mill", root / "loom"
        for folder in (mill, other):
            (folder / ".git").mkdir(parents=True)
        subprocess.run([moult, "init"], check=True, capture_output=True)
        out, _ = hook(moult, "start", mill, "first")
        typed(moult, "rule", "--trigger", "kettle", RULE)
        typed(moult, "rule", "--scope", "project:mill", OWN)
        out, _ = hook(moult, "start", mill, "second", source="startup")
        assert RULE in out and OWN in out, out

        for state in ("busy", "damaged"):
            registry = store / "projects"
            whole = registry.read_bytes()
            held = None
            if state == "busy":
                held = open(store / "store.lock", "r+")
                fcntl.flock(held, fcntl.LOCK_EX)
            else:
                registry.write_bytes(b"moult projects 1\nnonsense\n")
            try:
                for folder, own in ((mill, True), (other, False)):
                    thread = f"{state}-{folder.name}"
                    out, took = hook(moult, "start", folder, thread, source="startup")
                    assert RULE in out and (OWN in out) == own, (state, folder, out)
                    assert "Moult couldn't tell for certain" in out or "LIST OF PROJECTS" in out, (state, out)
                    assert took < 5, took
                    out, _ = hook(moult, "start", folder, thread, source="compact")
                    assert RULE in out and (OWN in out) == own, (state, folder, out)
                    out, _ = hook(moult, "prompt", folder, thread + "-new")
                    assert RULE in out, (state, folder, out)
                    out, _ = hook(moult, "tool", folder, thread, tool_name="Bash", tool_input={"command": "lift kettle"})
                    assert RULE in out, (state, folder, out)
                    out, _ = hook(moult, "compact", folder, thread)
                    # The rules themselves come whole with the start after it.
                    assert "the first step after it is to renew" in out, (state, folder, out)
            finally:
                if held:
                    held.close()
                registry.write_bytes(whole)
        out, _ = hook(moult, "start", mill, "last", source="startup")
        assert RULE in out and OWN in out and "certain" not in out, out
        list_goes_along(moult, root, mill)
    print("PASS rules are given whatever is busy or broken")


def list_goes_along(moult, root, mill):
    """After a restore elsewhere each project of one name has its own notes."""
    second = root / "elsewhere" / "mill"
    (second / ".git").mkdir(parents=True)
    hook(moult, "start", second, "of-the-second", source="startup")
    subprocess.run([moult, "remember", "--kind", "fact", "--scope", "project", "The second mill has no gear."],
                   cwd=second, check=True, capture_output=True)
    before = os.environ["MOULT_DIR"]
    names = subprocess.run([moult, "project"], check=True, capture_output=True, text=True).stdout.split()
    assert "mill" in names and "mill-2" in names, names
    for way in ("backup", "export"):
        subprocess.run([moult, way, str(root / way)], check=True, capture_output=True)
        os.environ["MOULT_DIR"] = str(root / ("from-" + way))
        typed(moult, "restore", str(root / way))
        there = subprocess.run([moult, "project"], check=True, capture_output=True, text=True).stdout.split()
        assert there == names, (way, there, names)
        # The second one comes first here, and is still the second.
        out, _ = hook(moult, "start", second, "again", source="startup")
        assert "claude-mill-2" in out, out
        os.environ["MOULT_DIR"] = before


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
