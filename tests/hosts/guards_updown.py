#!/usr/bin/env python3
"""Guards that an older Moult set, up to this one and back: tests/hosts/guards_updown.py MOULT OLDER

The user switched them on in the older program (0.5.0 or later), at a terminal. After the
upgrade each has to act as before, also once this Moult wrote to the store and marked a
guarded rule for AGENTS.md, and so it is after going back.
"""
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

NEW, OLD = map(os.path.abspath, sys.argv[1:3])
top = tempfile.TemporaryDirectory()
root = Path(os.path.realpath(top.name))
project, store = root / "mill", root / "store"
(project / ".git").mkdir(parents=True)
(project / "weir").mkdir()
ENV = {"PATH": "/usr/bin:/bin", "HOME": str(root), "MOULT_DIR": str(store), "MOULT_SESSION": "amber"}
passed = failed = 0


def check(what, fits, more=""):
    global passed, failed
    if fits:
        passed += 1
        print(f"ok   {what}")
    else:
        failed += 1
        print(f"FAIL {what}: {str(more)[:600]!r}")


def run(program, *args, given=""):
    return subprocess.run([program, *args], env=ENV, input=given, capture_output=True, text=True, cwd=project, timeout=60)


def typed(program, *args):
    """As the user at a terminal, who types the code; gives the number of the note after it."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(project)
        os.execve(program, [program, *args], ENV)
    out, sent, end = b"", False, time.monotonic() + 30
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
        if out.endswith(b"Enter shows the next one: "):
            os.write(fd, b"\n")
        code = re.search(rb"Type (\S+) to agree:", out)
        if code and not sent:
            os.write(fd, code[1] + b"\n")
            sent = True
    else:
        os.kill(pid, 9)
    os.close(fd)
    status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    text = out.decode(errors="replace")
    # Behind the code: "#5", and then maybe what it takes the place of.
    numbers = re.findall(r"#(\d+)", text.split("to agree:")[-1])
    if status != 0 or not numbers:
        raise SystemExit(f"FAIL {args} ended with {status}: {text}")
    return numbers[0]


def noted(program, *args):
    result = run(program, "remember", "--kind", "fact", *args)
    assert result.returncode == 0, result.stderr
    return re.findall(r"#(\d+)", result.stdout)[-1]


def decides(program, tool, given, who="claude"):
    result = run(program, "hook", "tool", "--as", who, given=json.dumps({"tool_name": tool, "cwd": str(project), "tool_input": given}))
    if not result.stdout.strip():
        return "nothing", result.stdout
    return json.loads(result.stdout)["hookSpecificOutput"].get("permissionDecision", "nothing"), result.stdout


STEPS = [
    ("the command is asked about", "ask", "Bash", {"command": "sluice flash --all"}, "claude"),
    ("in Codex, which can't ask, it is stopped", "deny", "Bash", {"command": "sluice flash --all"}, "codex"),
    ("a change below the path is stopped", "deny", "Write", {"file_path": str(project / "weir" / "gate"), "content": "open"}, "claude"),
    ("the tool is stopped", "deny", "mcp__mail__send", {"to": "the miller"}, "claude"),
    ("a step without a guard goes through", "nothing", "Bash", {"command": "ls -l"}, "claude"),
    ("and so does a change elsewhere", "nothing", "Write", {"file_path": str(project / "notes"), "content": "open"}, "claude"),
]


def acts(program, when):
    for what, wanted, tool, given, who in STEPS:
        decision, said = decides(program, tool, given, who)
        check(f"{when}: {what}", decision == wanted, said)
    listed = run(program, "guard").stdout
    check(f"{when}: all three guards are listed", all(word in listed for word in ("sluice flash", "weir", "mcp__mail__*")), listed)
    whole = run(program, "check")
    check(f"{when}: the store is whole", whole.returncode == 0, whole.stdout + whole.stderr)


def reads(program, numbers):
    """The notes as `get` shows them, without how long ago that was."""
    return {number: re.sub(r"\b\d+(s|min|h)\b", "", run(program, "get", number).stdout) for number in numbers}


assert run(OLD, "init").returncode == 0
asks = typed(OLD, "guard", typed(OLD, "rule", "Ask me before you flash the sluice."), "--command", "sluice flash")
stops = typed(OLD, "guard", typed(OLD, "rule", "The weir stays as it is."), "--path", str(project / "weir"), "--stop")
strict = typed(OLD, "guard", typed(OLD, "rule", "No letters from here."), "--tool", "mcp__mail__*", "--stop", "--strict")
kettle = noted(OLD, "The kettle is copper.")
first = noted(OLD, "--key", "spoon", "The spoon is tin.")
spoon = noted(OLD, "--key", "spoon", "The spoon is silver.")
typed(OLD, "archive", first)
numbers = [asks, stops, strict, kettle, first, spoon]
before = reads(OLD, numbers)
acts(OLD, "set by the older one")

acts(NEW, "after the upgrade")
after = reads(NEW, numbers)
for number in numbers:
    check(f"after the upgrade: #{number} reads the same", before[number] and before[number] == after[number], (before[number], after[number]))

ladle = noted(NEW, "The ladle is oak.")
marked = typed(NEW, "agents-md", "--mark", stops)
check("the marked rule has a new number", marked != stops, marked)
acts(NEW, "after a note and a mark")
check("the guard goes with the new number", f"#{marked}" in run(NEW, "guard").stdout and f"#{stops} " not in run(NEW, "guard").stdout, run(NEW, "guard").stdout)
check("the rule is ready for AGENTS.md", "The weir stays as it is." in run(NEW, "agents-md").stdout, run(NEW, "agents-md").stdout)

acts(OLD, "back in the older one")
kept = [asks, strict, kettle, first, spoon]
again = reads(OLD, kept)
for number in kept:
    check(f"back in the older one: #{number} reads the same", before[number] == again[number], (before[number], again[number]))
check("back in the older one: the new note is there", "The ladle is oak." in run(OLD, "get", ladle).stdout)
check("back in the older one: the marked rule is there", "The weir stays as it is." in run(OLD, "get", marked).stdout)

noted(OLD, "The bowl is blue.")
acts(NEW, "up again after the older one wrote")
for program, name in ((NEW, "this one"), (OLD, "the older one")):
    away = Path(f"{store}-away")
    store.rename(away)
    decision, said = decides(program, "mcp__mail__send", {"to": "the miller"})
    away.rename(store)
    check(f"without the store the strict guard stops in {name}", decision == "deny", said)

top.cleanup()
print(f"FAILED: {failed}, and {passed} passed" if failed else f"PASS: {passed} cases")
raise SystemExit(1 if failed else 0)
