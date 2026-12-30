#!/usr/bin/env python3
"""Two folders of one name, and a list of projects that is damaged or gone: the user's
guards hold all the same, no project gets another one's name, and it is said.

Usage: python3 tests/hosts/lists.py MOULT
"""
import json, os, pty, re, shutil, subprocess, sys, tempfile
from pathlib import Path

MOULT = os.path.abspath(sys.argv[1])
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:700]}"))
    bad += not good


def typed(env, at, *args):
    """A command that wants the user's code, at a terminal. Gives what was shown."""
    pid, end = pty.fork()
    if pid == 0:
        os.chdir(at)
        os.execve(MOULT, [MOULT, *args], env)
    seen, answered = "", False
    while True:
        try:
            piece = os.read(end, 4096).decode(errors="replace")
        except OSError:
            break
        if not piece:
            break
        seen += piece
        if seen.endswith("Enter shows the next one: "):
            os.write(end, b"\n")
        code = re.search(r"Type (\d+) to agree:", seen)
        if code and not answered:
            os.write(end, (code[1] + "\n").encode())
            answered = True
    assert os.waitpid(pid, 0)[1] == 0, seen
    return seen


def main():
    with tempfile.TemporaryDirectory() as base:
        base = Path(base).resolve()
        first, second, third = base / "a/mill", base / "b/mill", base / "c/mill"
        for at in (first, second, third):
            at.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", at], check=True)
        store = base / "store"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": str(base), "MOULT_DIR": str(store)}

        def run(*args, at=second, given="", **more):
            return subprocess.run([MOULT, *args], cwd=at, env=env | more, input=given, capture_output=True, text=True, timeout=30)

        def step(command, program="claude", at=second, **more):
            told = {"hook_event_name": "PreToolUse", "session_id": "s-1", "cwd": str(at), "tool_name": "Bash", "tool_input": {"command": command}}
            done = run("hook", "tool", "--as", program, at=at, given=json.dumps(told), **more)
            assert done.returncode == 0, done
            return done.stdout

        def decided(out):
            said = json.loads(out).get("hookSpecificOutput", {}) if out else {}
            return said.get("permissionDecision", "")

        assert run("init").returncode == 0
        for at in (first, second):
            run("hook", "start", "--as", "claude", at=at)
        check("two folders of one name are two projects", "mill-2" in run("project").stdout)
        rule = re.findall(r"#(\d+)", typed(env, second, "rule", "Never open the weir without me.", "--scope", "project").split("to agree:")[-1])[0]
        typed(env, second, "guard", rule, "--command", "weir open", "--stop", "--strict")
        mark = re.findall(r"#(\d+)", typed(env, first, "rule", "Oil the wheel of the first mill.", "--scope", "project").split("to agree:")[-1])[0]
        typed(env, first, "agents-md", "--mark", mark)
        check("control: the guard stops the step", decided(step("./weir open --all")) == "deny")
        check("control: another project's step runs", step("./weir open --all", at=first) == "")

        listed = store / "projects"
        good = listed.read_bytes()
        for how, spoil in (("damaged", lambda: listed.write_bytes(good + b"not a line of the list\n")), ("gone", listed.unlink)):
            for program in ("claude", "codex"):
                listed.write_bytes(good)
                spoil()
                out = step("./weir open --all", program)
                check(f"list {how}, {program}: the step is stopped", decided(out) == "deny", out)
                check(f"list {how}, {program}: it is said why any guard holds", "LIST OF PROJECTS CAN'T BE READ" in out, out)
                check(f"list {how}, {program}: a step that nobody guards runs without a word", step("ls", program) == "")
            check(f"list {how}: no folder was given a name", not listed.exists() or listed.read_bytes() != good and b"moult projects 1\nproject" not in listed.read_bytes().replace(good, b""))
            out = run("agents-md", "--write")
            check(f"list {how}: no other project's rule comes into AGENTS.md", out.returncode != 0 and not (second / "AGENTS.md").exists(), out)
            check(f"list {how}: and the reason is the list", "list of projects" in out.stderr, out.stderr)
            check(f"list {how}: doctor says it", "LIST OF PROJECTS CAN'T BE READ" in run("doctor").stdout)
            check(f"list {how}: the start says it", "LIST OF PROJECTS CAN'T BE READ" in run("hook", "start", "--as", "claude").stdout)
            copy = base / f"copy-{how}"
            check(f"list {how}: a backup is made", run("backup", str(copy)).returncode == 0)
            check(f"list {how}: and the copy says the same", "LIST OF PROJECTS CAN'T BE READ" in run("doctor", MOULT_DIR=str(copy)).stdout)

        # A conversation that began meanwhile goes on under the right project.
        listed.unlink(missing_ok=True)
        run("hook", "start", "--as", "claude", CLAUDE_CODE_SESSION_ID="s-1")
        listed.write_bytes(good)
        check("with the list back the guard holds in a conversation that began without it", decided(step("./weir open --all", CLAUDE_CODE_SESSION_ID="s-1")) == "deny")
        check("and the other project's step runs again", step("./weir open --all", at=first) == "")
        check("the names are as they were", listed.read_bytes().count(b"\n") == good.count(b"\n"))

        # Without a last backup the user can begin a new list.
        listed.unlink()
        (store / "store.projects").unlink(missing_ok=True)
        run("hook", "start", "--as", "claude", at=third)
        check("a new list is made if the user takes the mark away too", listed.exists() and "mill" in run("project", at=third).stdout)
        out = run("guard").stdout
        check("a guard whose project no folder has is named", "NO FOLDER" in out and "moult project use mill-2" in out, out)
        run("hook", "start", "--as", "claude")
        check("control: its old folder got another name", "NO FOLDER" in run("guard").stdout, run("guard").stdout)
        typed(env, second, "project", "use", "mill-2")
        run("hook", "start", "--as", "claude", CLAUDE_CODE_SESSION_ID="s-9")
        check("what it advises brings the guard back", "NO FOLDER" not in run("guard").stdout and decided(step("./weir open --all", CLAUDE_CODE_SESSION_ID="s-9")) == "deny", (run("project").stdout, run("guard").stdout))
        # A store that never had one isn't damaged.
        young = base / "young"
        run("init", MOULT_DIR=str(young))
        check("a new store has no list to miss", "LIST OF PROJECTS" not in run("doctor", MOULT_DIR=str(young)).stdout)
    print("FAILED" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
