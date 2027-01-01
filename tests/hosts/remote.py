"""Credential editing, request binding, revocation and hook failure formats."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time

from history import confirm, replacing, run
from sessions import Session, stored


FAILURE = "Moult can't be reached. Rules you were given still hold; there may be newer ones. Tell the user."


class RemoteSession(Session):
    def __init__(self, moult, ssh, credential, project):
        self.next_id = 1
        self.process = subprocess.Popen(
            [moult, "remote-gate", str(ssh), credential],
            env=dict(os.environ, SSH_ORIGINAL_COMMAND=f"mcp {project}"),
            text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.send("initialize", dict(
            protocolVersion="2025-11-25", capabilities={},
            clientInfo=dict(name="remote-test", version="1"),
        ))
        self.send("notifications/initialized", {}, notify=True)


def hook_formats(moult, root):
    fail = root / "ssh"
    fail.write_text("#!/bin/sh\nexit 255\n")
    fail.chmod(0o700)
    env = dict(os.environ, PATH=f"{root}:{os.environ['PATH']}")
    for program in ("claude", "codex", "copilot", "gemini", "antigravity", "cursor", "hermes", "opencode", "qwen"):
        settings = run(moult, "setup", program, "--remote", "moult-test", "--project", "mill")
        assert "moult-test" in settings, settings
        if program == "hermes":
            # It splits the line itself and starts the first word, without a shell.
            line = json.loads(re.search(r'- command: (".*")', settings).group(1))
            result = subprocess.run(shlex.split(line), env=env, input="", text=True, capture_output=True, check=True)
            assert FAILURE in json.loads(result.stdout)["context"], result
            continue
        commands = re.findall(r'"(if moult_context=\$\((?:[^"\\]|\\.)*)"', settings)
        if program == "opencode":
            assert not commands, settings
            continue
        assert commands, settings
        for command in commands:
            shell = json.loads(f'"{command}"')
            result = subprocess.run(["sh", "-c", shell], env=env, input="", text=True, capture_output=True, check=True)
            if program in ("claude", "codex", "qwen") and " hook " in shell and " tool " not in shell:
                assert result.stdout.strip() == FAILURE, result.stdout
            else:
                packet = json.loads(result.stdout)
                assert FAILURE in json.dumps(packet), packet
                assert ("NOT checked against the user's guards" in json.dumps(packet)) == (" tool " in shell), packet


def rules_over_ssh(moult, ssh, credential):
    """A remote hook gives the rules with a damaged list, and where nothing can be written."""
    confirm(moult, "rule", "Snuff the candle at dusk.")

    def hook():
        done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, SSH_ORIGINAL_COMMAND="hook claude start"), timeout=15)
        assert done.returncode == 0 and "Snuff the candle" in done.stdout, done
        return done.stdout
    assert "LIST OF PROJECTS" not in hook()
    listed = Path(os.environ["MOULT_DIR"]) / "projects"
    whole = listed.read_bytes() if listed.exists() else None
    listed.write_bytes(b"nonsense\n")
    assert "LIST OF PROJECTS CAN'T BE READ" in hook()
    listed.unlink() if whole is None else listed.write_bytes(whole)
    # Two conversations on one key: a rule that comes later is told to both.
    def talk(event, conversation):
        done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, timeout=15,
                              input=json.dumps(dict(session_id=conversation)), env=dict(os.environ, SSH_ORIGINAL_COMMAND=f"hook claude {event}"))
        assert done.returncode == 0, done
        return done.stdout
    for conversation in ("one", "two"):
        assert "Snuff the candle" in talk("start", conversation)
        assert "Snuff the candle" not in talk("prompt", conversation)
    confirm(moult, "rule", "Trim the wick at noon.")
    for conversation in ("one", "two"):
        assert "Trim the wick" in talk("prompt", conversation), conversation
        assert "Trim the wick" not in talk("prompt", conversation), conversation
    # The time of last use is due to be written, and can't be.
    kept = ssh / "moult-credentials"
    before = kept.read_text()
    lines = before.splitlines()
    parts = lines[1].split("\t")
    parts[6] = "5"
    kept.write_text("\n".join([lines[0], "\t".join(parts), *lines[2:]]) + "\n")
    ssh.chmod(0o500)
    try:
        hook()
    finally:
        ssh.chmod(0o700)
        kept.write_text(before)
    # Another agent's note replaces the list at just that moment.
    with replacing(kept):
        for _ in range(60):
            hook()
    # One that others can read is refused, after a second look.
    kept.chmod(0o644)
    begin = time.monotonic()
    done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, stdin=subprocess.DEVNULL,
                          env=dict(os.environ, SSH_ORIGINAL_COMMAND="hook claude start"), timeout=15)
    assert done.returncode and "unexpected owner, mode or links" in done.stderr and not done.stdout, done
    assert time.monotonic() - begin >= 0.2
    kept.chmod(0o600)
    hook()


def guards_over_ssh(moult, ssh, credential):
    """A guard stops a step on another machine too, and a key can't end or make one."""
    confirm(moult, "rule", "Ask me before you flash the sluice.")
    number = re.search(r"#(\d+)", run(moult, "search", "sluice")).group(1)
    confirm(moult, "guard", number, "--command", "sluice flash")

    def step(program, command):
        call = dict(tool_name="Bash", cwd="/home/ann/mill", tool_input=dict(command=command))
        done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, timeout=15,
                              input=json.dumps(call), env=dict(os.environ, SSH_ORIGINAL_COMMAND=f"hook {program} tool"))
        assert done.returncode == 0, done
        return json.loads(done.stdout)["hookSpecificOutput"].get("permissionDecision") if done.stdout.strip() else None
    assert step("claude", "cd gate && sluice flash") == "ask"
    assert step("codex", "sluice flash") == "deny"
    assert step("claude", "ls") is None
    for command in ("guard", "guard 1 --off", "hook claude tool --as claude"):
        done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, timeout=15,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, SSH_ORIGINAL_COMMAND=command))
        assert done.returncode, done
    assert step("claude", "sluice flash") == "ask"


def main(moult):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        home = root / "home"
        ssh = home / ".ssh"
        ssh.mkdir(parents=True, mode=0o700)
        os.environ.update(HOME=str(home), MOULT_DIR=str(root / "store"))
        run(moult, "init")
        key = root / "test-key"
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
        auth = ssh / "authorized_keys"
        other = b"# Unrelated byte \xff\n# Missing newline at EOF"
        auth.write_bytes(other)
        auth.chmod(0o600)
        address = "100.64.0.17"
        confirm(moult, "remote", "add", "client-one", str(key) + ".pub",
                "--from", address, "--project", "mill")
        installed = auth.read_bytes()
        assert installed.endswith(other), installed
        assert b'restrict,from="100.64.0.17",command=' in installed
        assert (ssh / "authorized_keys.moult-before").read_bytes() == other
        assert stat.S_IMODE(auth.stat().st_mode) == 0o600
        credential = re.search(rb"moult:([0-9a-f]{64})\n", installed)[1].decode()
        listed = run(moult, "remote", "list")
        fingerprint = run("ssh-keygen", "-lf", str(key) + ".pub").split()[1]
        assert f"client-one {fingerprint}" in listed and "never used" in listed, listed
        run(moult, "remember", "--kind", "fact", "--scope", "project:island", "The amber beacon holds.")

        session = RemoteSession(moult, ssh, credential, "another")
        try:
            first = stored(session.tool("moult_remember", kind="fact", scope="project", text="The green candle is gone."))
            note = run(moult, "get", first)
            assert "author: client-one" in note and "scope: project:mill" in note, note
            assert "amber beacon" in session.tool("moult_search", query="beacon", everywhere=True)
            for operation in ("backup", "export"):
                target = root / operation
                run(moult, operation, str(target))
                for info in target.rglob("*"):
                    if info.is_file():
                        assert info.name != "moult-credentials", info
                        content = info.read_bytes()
                        assert credential.encode() not in content and fingerprint.encode() not in content, info
            for count in range(59):
                session.tool("moult_remember", kind="log", text=f"Test spool {count}.")
            limited = session.tool("moult_remember", kind="log", text="The limit is reached.", error=True)
            assert "60 writes" in limited, limited
            # As after a clock that was an hour ahead was set back.
            kept = ssh / "moult-credentials"
            lines = kept.read_text().splitlines()
            parts = lines[1].split("\t")
            assert len(parts[7].split()) == 60, parts
            parts[7] = " ".join(str(int(at) + 3600) for at in parts[7].split())
            kept.write_text("\n".join([lines[0], "\t".join(parts), *lines[2:]]) + "\n")
            session.tool("moult_remember", kind="log", text="The clock is right again.")
            assert "used" in run(moult, "remote", "list")
            rules_over_ssh(moult, ssh, credential)
            guards_over_ssh(moult, ssh, credential)
            # Left by a program that was stopped while it wrote; one is the user's.
            (ssh / "moult-credentials.moult-new").write_bytes(b"moult cred")
            (ssh / "authorized_keys.moult-new").write_bytes(b"half")
            (ssh / "authorized_keys.new").write_bytes(b"the user's own")
            confirm(moult, "remote", "revoke", "client-one")
            # At once: one of several tries is quicker than the wait before a second look.
            took = []
            for _ in range(8):
                begin = time.monotonic()
                done = subprocess.run([moult, "remote-gate", str(ssh), credential], text=True, capture_output=True, stdin=subprocess.DEVNULL,
                                      env=dict(os.environ, SSH_ORIGINAL_COMMAND="hook claude start"), timeout=15)
                took.append(time.monotonic() - begin)
                assert done.returncode and "revoked" in done.stderr and not done.stdout, done
            assert min(took) < 0.2, took
            assert auth.read_bytes() == other
            assert (ssh / "authorized_keys.new").read_bytes() == b"the user's own"
            assert not list(ssh.glob("*.moult-new"))
            session.process.stdin.write(json.dumps(dict(
                jsonrpc="2.0", id=982, method="tools/call",
                params=dict(name="moult_search", arguments=dict(query="candle")),
            )) + "\n")
            session.process.stdin.flush()
            denied = json.loads(session.process.stdout.readline())
            assert denied["id"] == 982 and "revoked" in denied["error"]["message"], denied
            session.process.wait(timeout=5)
        finally:
            session.close()

        more = [root / f"parallel-{n}" for n in range(2)]
        for test_key in more:
            run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(test_key))
        with ProcessPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(confirm, moult, "remote", "add", test_key.name,
                                str(test_key) + ".pub", "--from", address) for test_key in more]
            for job in jobs:
                job.result(timeout=15)
        assert auth.read_bytes().count(b"restrict,") == 2 and auth.read_bytes().endswith(other)
        for test_key in more:
            confirm(moult, "remote", "revoke", test_key.name)
        assert auth.read_bytes() == other

        # One address, a network, or anywhere if that is said; nothing that
        # OpenSSH would read as a pattern, or not at all.
        for place in ("192.168.1.7", "10.1.0.0/16", "2001:db8::/32", "fd7a::1", "any"):
            confirm(moult, "remote", "add", "placed", str(key) + ".pub", "--from", place)
            begin = b"restrict,command=" if place == "any" else f'restrict,from="{place}",command='.encode()
            assert auth.read_bytes().startswith(begin), auth.read_bytes()
            confirm(moult, "remote", "revoke", "placed")
        assert auth.read_bytes() == other
        for place in ("*", "10.1.2.0/16", "10.1.0.0/016", "0.0.0.0/0", "10.0.0.1,!10.0.0.2", '1.2.3.4",command="sh', "mill.example", ""):
            try:
                confirm(moult, "remote", "add", "placed", str(key) + ".pub", "--from", place)
            except AssertionError:
                pass
            else:
                raise AssertionError(f"--from {place} was accepted")
        assert auth.read_bytes() == other

        # A symlink is neither read nor overwritten by an addition.
        auth.unlink()
        target = root / "unrelated"
        target.write_bytes(other)
        auth.symlink_to(target)
        try:
            confirm(moult, "remote", "add", "client-two", str(key) + ".pub", "--from", address)
        except AssertionError:
            pass
        else:
            raise AssertionError("a linked authorized_keys was accepted")
        assert auth.is_symlink() and target.read_bytes() == other
        hook_formats(moult, root)


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
