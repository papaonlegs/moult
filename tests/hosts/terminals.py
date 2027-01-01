#!/usr/bin/env python3
"""At a terminal the user is always asked, also while many other terminals are opened and
closed: a Mac can then fail to say for a moment what an open file is. Every note is made up.

Usage: python3 tests/hosts/terminals.py MOULT
"""
import os, pty, re, subprocess, sys, tempfile

MOULT = os.path.abspath(sys.argv[1])
SESSIONS, QUESTIONS = 4, 200


def asked(env, n):
    """Whether `moult rule` shows its code and stores the rule as the user's."""
    pid, end = pty.fork()
    if pid == 0:
        os.execve(MOULT, [MOULT, "rule", f"Made-up rule {n}. " + "Move the toy boat. " * 16], env)
    seen, answered = b"", False
    while True:
        try:
            piece = os.read(end, 4096)
        except OSError:
            break
        if not piece:
            break
        seen += piece
        code = re.search(rb"Type (\d+) to agree: ", seen)
        if code and not answered:
            os.write(end, code[1] + b"\n")
            answered = True
    os.close(end)
    os.waitpid(pid, 0)
    return answered and b"no terminal" not in seen, seen


def main():
    with tempfile.TemporaryDirectory() as base:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))} | {"HOME": base, "MOULT_DIR": base + "/store", "MOULT_SESSION": "calm-egret"}
        subprocess.run([MOULT, "init"], env=env, check=True, capture_output=True)
        children = []
        for number in range(SESSIONS):
            env = dict(env, MOULT_DIR=f"{base}/store-{number}")
            subprocess.run([MOULT, "init"], env=env, check=True, capture_output=True)
            pid = os.fork()
            if pid == 0:
                missed = [seen for good, seen in (asked(env, n) for n in range(QUESTIONS)) if not good]
                if missed:
                    print(f"FAIL {len(missed)} of {QUESTIONS} weren't asked: {missed[0][-200:]!r}", flush=True)
                os._exit(bool(missed))
            children.append(pid)
        bad = sum(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) != 0 for pid in children)
    print("FAILED" if bad else f"PASS: asked {SESSIONS * QUESTIONS} times")
    sys.exit(bool(bad))


main()
