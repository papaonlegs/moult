#!/usr/bin/env python3
"""A guard in Goose: the hook gets a call as Goose 1.64.0 tells of it, and its answer is
read by Goose's rules, where any word but `block` lets the step run.

Usage: python3 tests/hosts/goose.py MOULT
"""
import json, os, pty, re, subprocess, sys, tempfile
from pathlib import Path

MOULT = os.path.abspath(sys.argv[1])


def typed(env, at, *args):
    """A command that wants the user's code, at a terminal. Gives the note's number."""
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
        code = re.search(r"Type (\d+)", seen)
        if code and "to agree:" in seen and not answered:
            os.write(end, (code[1] + "\n").encode())
            answered = True
    assert os.waitpid(pid, 0)[1] == 0, seen
    return re.findall(r"#(\d+)", seen.split("to agree:")[-1])[0]


def read_by_goose(done):
    """docs/guides/context-engineering/hooks.md there, "stdout is the decision channel"."""
    if done.returncode == 2:
        return "blocked", done.stderr
    try:
        said = json.loads(done.stdout) if done.stdout.startswith("{") else {}
    except ValueError:
        said = {}
    if said.get("decision") == "block":
        return "blocked", said.get("reason", "")
    if done.returncode == 0 and (not done.stdout or said.get("decision") == "allow"):
        return "allowed", ""
    return "no decision", done.stdout


def main():
    with tempfile.TemporaryDirectory() as base:
        base = Path(base).resolve()
        mill, dam, plugin = base / "mill", base / "dam", base / "home/.agents/plugins/moult"
        for at in (mill, dam, plugin):
            at.mkdir(parents=True)
        for at in (mill, dam):
            subprocess.run(["git", "init", "-q", at], check=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": str(base / "home"), "MOULT_DIR": str(base / "store")}
        subprocess.run([MOULT, "init"], env=env, check=True, capture_output=True)

        def step(command, at, program="goose", folder="working_dir", tool="shell"):
            told = {"event": "PreToolUse", "session_id": "s-1", "matcher_context": tool, "tool_name": tool,
                    "tool_input": {"command": command}, "tool_call_id": "c-1"} | ({folder: str(at)} if at else {})
            return subprocess.run([MOULT, "hook", "tool", "--as", program], cwd=plugin if program in ("goose", "plugin") else at, env=env, input=json.dumps(told),
                                  capture_output=True, text=True, timeout=30)

        rule = typed(env, mill, "rule", "Ask before you flash the sluice.", "--scope", "project:mill")
        typed(env, mill, "guard", rule, "--command", "sluice flash")
        typed(env, mill, "rule", "Oil the wheel.", "--trigger", "sluice")

        what, why = read_by_goose(step("cd gate && sluice flash -a", mill))
        assert what == "blocked" and "Ask before you flash the sluice." in why, (what, why)
        # A step that no guard catches, with a reminder or without, isn't a failed hook.
        for command in ("ls", "sluice list"):
            assert read_by_goose(step(command, mill)) == ("allowed", ""), command
        # The folder that the hook is told decides whose guard it is; without one, every guard acts.
        assert read_by_goose(step("sluice flash", dam))[0] == "allowed"
        assert read_by_goose(step("sluice flash", None))[0] == "blocked"
        # The plugin's folder has become no project.
        listed = subprocess.run([MOULT, "project"], env=env, cwd=base, capture_output=True, text=True, check=True).stdout
        assert "mill" in listed and "moult" not in listed, listed

        # Control: what the others are given isn't changed, and Goose would obey none of it.
        for program, folder in (("claude", "cwd"), ("codex", "cwd"), ("plugin", "cwd")):
            done = step("sluice flash", mill, program, folder, "Bash")
            said = json.loads(done.stdout)
            if program == "plugin":
                assert set(said) == {"decision", "reason"} and said["decision"] == "deny", said
            else:
                assert set(said) == {"hookSpecificOutput"}, said
                assert said["hookSpecificOutput"]["permissionDecision"] == ("ask" if program == "claude" else "deny"), said
            assert read_by_goose(done)[0] == "no decision", program
    print("PASS: Goose stops at a guard, and the others' answers are as before")


main()
