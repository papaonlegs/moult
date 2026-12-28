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
        numbers_pass_over_notes(moult, root)
        hermes_has_no_folder(moult, root)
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


def numbers_pass_over_notes(moult, root):
    """A store from before the list: a second `api` never becomes the real `api-2`."""
    os.environ["MOULT_DIR"] = str(root / "older")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", "--scope", "project:api", "The api door stays shut.")
    typed(moult, "rule", "--scope", "project:api-2", "The api-2 door stays open.")
    typed(moult, "rule", "--scope", "project:api-3", "The api-3 door is red.")
    said = {}
    for place in ("x/api", "y/api", "z/api-2"):
        folder = root / "doors" / place
        (folder / ".git").mkdir(parents=True)
        said[place], _ = hook(moult, "start", folder, place, source="startup")
    assert "api door" in said["x/api"] and "api-2 door" not in said["x/api"], said
    assert "api door" in said["y/api"] and "Moult calls this project api-4, because" in said["y/api"], said
    assert "api-2 door" not in said["y/api"] and "api-3 door" not in said["y/api"], said
    assert "api-2 door" in said["z/api-2"] and "Moult calls" not in said["z/api-2"], said
    # A folder whose name a number has taken meanwhile is told so.
    folder = root / "doors" / "w" / "api-4"
    (folder / ".git").mkdir(parents=True)
    out, _ = hook(moult, "start", folder, "w", source="startup")
    assert "Moult calls this project api-4-2, because another one had the name api-4 first.\n" in out, out


def hermes_has_no_folder(moult, root):
    """Its hooks run in the folder of a program that serves all conversations."""
    os.environ["MOULT_DIR"] = str(root / "hermes")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", RULE)
    typed(moult, "rule", "--scope", "project:hermes-agent", "Only for work on Hermes itself.")
    typed(moult, "rule", "--scope", "project:mill", OWN)
    install = root / "hermes-agent"
    (install / ".git").mkdir(parents=True)

    def prompt(talk, first, **env):
        data = dict(hook_event_name="pre_llm_call", session_id=talk, cwd=str(install), extra=dict(is_first_turn=first))
        out = subprocess.run([moult, "hook", "prompt", "--as", "hermes"], cwd=install, input=json.dumps(data), text=True,
                             capture_output=True, check=True, timeout=10, env=dict(os.environ, **env)).stdout
        return json.loads(out)["context"] if out.strip() else ""

    for talk in ("one", "two"):
        out = prompt(talk, True)
        assert RULE in out and "Call moult_context with your task" in out, out
        assert "Hermes itself" not in out and OWN not in out and "session/hermes" not in out, out
        assert not prompt(talk, False), "nothing is new"
    typed(moult, "rule", "The upper gate stays shut.")
    for talk in ("one", "two"):
        assert "upper gate" in prompt(talk, False), f"{talk} doesn't hear of the new rule"
        assert not prompt(talk, False), "it is told once"
    out = prompt("three", True, MOULT_PROJECT="mill")
    assert OWN in out and "Call moult_context with your task before" not in out, out


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
