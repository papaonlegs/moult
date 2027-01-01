#!/usr/bin/env python3
"""A start names the notes of the session's project before what others reported: its own
with their short names, those of others by number alone. Every note is made up.

Usage: python3 tests/hosts/start.py MOULT
"""
import json, os, re, subprocess, sys, tempfile

MOULT = os.path.abspath(sys.argv[1])
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:900]}"))
    bad += not good


def main():
    with tempfile.TemporaryDirectory() as base:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))} | {"HOME": base}

        def run(*args, name="calm-egret", project="mill", store="one", code=0):
            done = subprocess.run([MOULT, *args], env=env | {"MOULT_DIR": f"{base}/{store}", "MOULT_SESSION": name, "MOULT_PROJECT": project}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
            assert done.returncode == code, (args, done)
            return done.stdout

        def note(text, *more, kind="fact", scope="", **who):
            scope = scope or "project:" + who.get("project", "mill")
            return int(run("remember", "--kind", kind, "--scope", scope, *more, text, **who).split()[0].strip("#,"))

        def line(said):
            found = [row for row in said.split("\n") if row.startswith("Notes of your project")]
            return found[0] if len(found) == 1 else found

        start = lambda **who: run("hook", "start", **who)
        run("init")
        check("without notes of the project there is no such line", line(start()) == [], start())
        for n in range(11):
            note(f"Shed rule number {n}.", kind="rule", scope="shared", name="brown-owl", project="barn")
        sluice = note("The sluice sticks in frost.", "--key", "mill/sluice")
        lamp = note("The lamp burns goose fat.", "--key", "secret-sounding/lamp", name="red-kite")
        weir = note("The weir leaks, the miller wrote.", "--key", "mill/weir", "--outside", "https://example.org/weir")
        bare = note("The roof is slate.")
        said = start()
        want = f"Notes of your project mill: #{bare}, #{weir} mill/weir, #{sluice} mill/sluice, #{lamp}"
        check("its own stand first, newest first and with their short names, and another session's is a number", line(said) == want, said)
        check("before what others reported", 0 <= said.find(want) < said.find("Reported by other sessions"), said)
        check("no word of another session's gets in, neither its text nor the name it chose", not re.search("lamp|goose|secret-sounding|Shed rule", said), said)
        check("nor the text of its own", "sticks in frost" not in said and "leaks" not in said, said)
        said = start(name="red-kite")
        check("for the other session it is the other way round", line(said) == f"Notes of your project mill: #{lamp} secret-sounding/lamp, #{bare}, #{weir}, #{sluice}", said)
        said = start(name="brown-owl", project="barn")
        check("another project hears nothing of it", line(said) == [] and "mill/" not in said, said)
        check("nor does a session without a project", line(start(project="")) == [])

        # What isn't named.
        rope = note("The rope is new.", "--key", "mill/rope")
        newer = note("The rope is old.", "--key", "mill/rope")
        others = [rope, note("The gate was oiled.", kind="log"), note("Who has the key?", kind="question"), note("Ask before you flush.", kind="rule"),
                  note("Flour is dear today.", "--key", "mill/today", "--until", "1700000000")]
        said = line(start())
        check("what was replaced, a log, a note whose time is over, and what has a line of its own aren't in it", f"#{newer} mill/rope" in said and not any(re.search(rf"#{n}\b", said) for n in others), (others, said))
        run("withdraw", str(weir))
        check("what was withdrawn isn't either", "mill/weir" not in line(start()), line(start()))

        # More than twelve, and names that would like to be more than names.
        for n in range(14):
            note(f"Cog {n} is oak.", "--key", f"cog/{n}")
        said = line(start())
        check("twelve are named, and how many there are", said.count("#") == 12 and said.endswith(" and more, 18 in all") and "#%d," % lamp not in said, said)
        told = run("status", name="new-session")
        size = len(start(name="new-session").encode())
        check("`moult status` gives the size of a start with it", f"about {size} bytes at its start" in told, (size, told))
    print("FAILED" if bad else "PASS")
    return 1 if bad else 0


sys.exit(main())
