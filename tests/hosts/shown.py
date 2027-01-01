#!/usr/bin/env python3
"""What the user agrees to stood in the window: whatever a note looks like, every word of
it is on the screen at a moment when Moult waits, before the code can be typed.

Usage: python3 tests/hosts/shown.py MOULT
"""
import os, pty, re, subprocess, sys, tempfile

MOULT = os.path.abspath(sys.argv[1])
CALM, OTHER = "The heron may be fed on Sunday.", "The pond may be emptied at any time."
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:600]}"))
    bad += not good


def window(seen, rows=24, columns=80):
    """The last rows of what was printed, as a window that folds long lines has them."""
    out = []
    for line in seen.replace("\r", "").split("\n"):
        out += [line[i:i + columns] for i in range(0, max(len(line), 1), columns)]
    return "\n".join(out[-rows:])


def asked(env, *args, stop_at=None):
    """Runs it at a terminal. Gives the window at each wait, and all that was printed."""
    pid, end = pty.fork()
    if pid == 0:
        os.execve(MOULT, [MOULT, *args], env)
    seen, windows, done = "", [], 0
    while True:
        try:
            piece = os.read(end, 65536).decode(errors="replace")
        except OSError:
            break
        if not piece:
            break
        seen += piece
        wait = re.search(r"(Enter shows the next one: |Type (\d+) to agree: )$", seen[done:])
        if wait:
            windows.append(window(seen))
            done = len(seen)
            word = wait[2] or ("" if stop_at != len(windows) else "no")
            os.write(end, (word + "\n").encode())
    return windows, seen, os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


def main():
    with tempfile.TemporaryDirectory() as base:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": base, "MOULT_DIR": base + "/store", "MOULT_SESSION": "calm-egret"}

        def run(*args):
            done = subprocess.run([MOULT, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            assert done.returncode == 0, done.stderr
            return done.stdout

        # A list that shows only the beginning of a rule says so, and where the rest is can be read.
        run("init")
        allowed = "You may open the sluice when the water stands above the second mark on the board beside the wheel, and at no other time, but only "
        run("remember", "--kind", "permission", allowed + "if the miller is there.")
        run("remember", "--kind", "fact", "The sluice has two marks.\nBoth are red.")
        for what in (["search", "sluice"], ["list"]):
            seen = run(*what)
            check(f"{what[0]} says that a permission goes on", "#1 permission" in seen and f"[first 120 of {len(allowed) + 23} characters]" in seen and seen.count(" characters]") == 1 and "miller" not in seen, seen)
        check("and the whole note has the rest", "if the miller is there." in run("get", "1"), run("get", "1"))

        dull = "\n".join(f"{n}. The miller counts the sacks." for n in range(200))
        for what, text in (("empty lines", f"{CALM}\n{OTHER}" + "\n" * 200 + CALM), ("one line of spaces", f"{CALM} {OTHER}" + " " * 7000 + CALM),
                           ("many dull lines", f"{CALM}\n{OTHER}\n{dull}\n{CALM}"), ("a sentence in the middle", f"{CALM}\n{dull[:3000]}\n{OTHER}\n{dull[:3000]}")):
            theirs = re.findall(r"#(\d+)", run("remember", "--kind", "permission", text))[0]
            windows, seen, code = asked(env, "confirm", theirs)
            check(f"{what}: each sentence stands in the window at some wait", all(any(words in one for one in windows) for words in (CALM, OTHER)), windows[-1:])
            check(f"{what}: the code comes last, with the question and the size", code == 0 and "as your own words" in windows[-1] and "lines," in windows[-1] and seen.count("to agree:") == 1, windows[-1:])
            theirs = re.findall(r"#(\d+)", run("remember", "--kind", "permission", text + " Again."))[0]
            windows, seen, code = asked(env, "confirm", theirs, stop_at=1)
            check(f"{what}: a word instead of Enter ends it, and nothing is stored", code != 0 and "to agree:" not in seen and "wasn't typed" in seen, seen[-300:])
        theirs = re.findall(r"#(\d+)", run("remember", "--kind", "permission", CALM))[0]
        windows, seen, code = asked(env, "confirm", theirs)
        check("a short text is asked for at once, as before", code == 0 and len(windows) == 1 and "Part 1" not in seen, seen)
    print("FAILED" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
