#!/usr/bin/env python3
"""The common package, as a program that keeps to Agent Plugins 1.1.0 would run it:
every process starts in the plugin's folder, and a hook is told the agent's one.

Usage: python3 tests/hosts/plugin.py MOULT
"""
import json, os, pty, re, subprocess, sys, tempfile
from pathlib import Path

MOULT = os.path.abspath(sys.argv[1])
ROOT = Path(__file__).resolve().parents[2] / "packaging/plugins/common"
HOOKS = json.loads((ROOT / "hooks.json").read_text())["hooks"]
SERVER = json.loads((ROOT / "mcp.json").read_text())["mcpServers"]["moult"]


def typed(env, at, *args):
    """A command that wants the user's code, at a terminal."""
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


def main():
    groups = 0
    with tempfile.TemporaryDirectory() as base:
        base = Path(base).resolve()
        (base / "bin").mkdir()
        (base / "bin/moult").symlink_to(MOULT)
        mill, dam = base / "mill", base / "dam"
        for at in (mill, dam):
            at.mkdir()
            subprocess.run(["git", "init", "-q", at], check=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": str(base / "home"), "MOULT_DIR": str(base / "store"), "PATH": f"{base}/bin:{env['PATH']}"}
        (base / "home").mkdir()
        subprocess.run([MOULT, "init"], env=env, check=True, capture_output=True)

        def hook(event, at, more=None, env=env):
            told = {"hook_event_name": event, "session_id": "s-1"} | (more or {})
            if at is not None:
                told["cwd"] = str(at)
            entry, = HOOKS[event]
            done = subprocess.run([entry["command"], *entry["args"]], cwd=ROOT, env=env, input=json.dumps(told),
                                  capture_output=True, text=True, timeout=30)
            assert done.returncode == 0, done
            if not done.stdout.strip():
                return None
            said = json.loads(done.stdout)
            # The format takes no other field, and no empty text.
            known = {"additional_context"} if event != "PreToolUse" else {"decision", "reason"}
            assert set(said) == known and all(isinstance(v, str) and v for v in said.values()), said
            return said

        def step(command, at, env=env):
            return hook("PreToolUse", at, {"tool_use_id": "t", "tool_name": "Bash", "tool_input": {"command": command}}, env)

        typed(env, mill, "rule", 'Say "sluice",\tnot \\gate.', "--scope", "project:mill")
        typed(env, mill, "rule", "Ask before you flash the sluice.", "--scope", "project:mill")
        typed(env, mill, "guard", "2", "--command", "sluice flash")
        typed(env, mill, "rule", "Keep the log.")

        # The project is the one that the hook is told, not the plugin's folder.
        start = hook("SessionStart", mill)["additional_context"]
        assert "flash the sluice" in start and "Keep the log." in start, start
        assert "sluice" in start and '"sluice"' in start, start
        other = hook("SessionStart", dam)["additional_context"]
        assert "Keep the log." in other and "flash the sluice" not in other, other
        groups += 1

        # A guard that would ask can only stop here, and says why.
        said = step("sluice flash -a", mill)
        assert said["decision"] == "deny" and "Ask before you flash the sluice." in said["reason"], said
        assert step("ls", mill) is None
        assert step("sluice flash -a", dam) is None
        groups += 1

        # Told no folder, or a wrong one: no project is claimed, and no rule kept back.
        for at in (None, "mill", base / "gone"):
            lost = hook("SessionStart", at)["additional_context"]
            assert "flash the sluice" in lost and "Keep the log." in lost, (at, lost)
            # Nor is a guard off: which project's it is can't be known, so it stops.
            assert step("sluice flash", at)["decision"] == "deny" and step("ls", at) is None, at
        listed = subprocess.run([MOULT, "project"], env=env, cwd=base, capture_output=True, text=True, check=True).stdout
        assert "mill" in listed and "common" not in listed, listed
        groups += 1

        # At a prompt it is told what changed, once.
        assert hook("UserPromptSubmit", mill) is None
        typed(env, mill, "rule", "Oil the wheel.", "--scope", "project:mill")
        assert "Oil the wheel." in hook("UserPromptSubmit", mill)["additional_context"]
        assert hook("UserPromptSubmit", mill) is None
        groups += 1

        # The server knows no project, says so by what it takes, and can store.
        calls = [("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}),
                 ("tools/call", {"name": "moult_remember", "arguments": {"kind": "fact", "scope": "shared", "text": "The gate has nine teeth."}}),
                 ("tools/call", {"name": "moult_search", "arguments": {"query": "teeth"}})]
        lines = [json.dumps({"jsonrpc": "2.0", "id": n, "method": m, "params": p}) for n, (m, p) in enumerate(calls)]
        lines.insert(1, json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        done = subprocess.run([SERVER["command"], *SERVER["args"]], cwd=ROOT, env=env, input="\n".join(lines) + "\n",
                              capture_output=True, text=True, timeout=30)
        answers = [json.loads(line) for line in done.stdout.splitlines()]
        assert "Remembered as" in json.dumps(answers[1]) and "nine teeth" in json.dumps(answers[2]), done
        groups += 1

        # A project named by the user goes before the folder.
        named = env | {"MOULT_SESSION": "agent-mill", "MOULT_PROJECT": "mill"}
        assert step("sluice flash", dam, named)["decision"] == "deny"
        groups += 1

        # The name of a session names no project, and `cwd` goes before another variable.
        for more in ({"MOULT_SESSION": "agent-7"}, {"CLAUDE_PROJECT_DIR": str(dam)}):
            assert step("sluice flash", mill, env | more)["decision"] == "deny", more
            assert "flash the sluice" in hook("SessionStart", mill, env=env | more)["additional_context"], more
        for more in ({"MOULT_SESSION": "agent-7"}, {"CLAUDE_PROJECT_DIR": str(mill)}):
            assert step("sluice flash", dam, env | more) is None, more
        ask = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "moult_remember", "arguments": {"kind": "fact", "scope": "project", "text": "The hoist is blue."}}})
        done = subprocess.run([SERVER["command"], *SERVER["args"]], cwd=ROOT, env=env | {"MOULT_SESSION": "agent-7"}, input="\n".join([*lines[:2], ask]) + "\n",
                              capture_output=True, text=True, timeout=30)
        assert "Remembered as" not in done.stdout, done
        listed = subprocess.run([MOULT, "project"], env=env, cwd=base, capture_output=True, text=True, check=True).stdout
        assert "mill" in listed and "common" not in listed, listed
        groups += 1

        # No store and no folder of Moult's: nothing breaks the format.
        fresh = {k: v for k, v in env.items() if k != "MOULT_DIR"} | {"HOME": str(base / "new")}
        (base / "new").mkdir()
        hook("SessionStart", mill, env=fresh), hook("UserPromptSubmit", mill, env=fresh), step("ls", mill, fresh)
        groups += 1
    print(f"PASS: {groups} groups")


main()
