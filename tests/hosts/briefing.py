#!/usr/bin/env python3
"""What moult_context leaves room for: long rules that other sessions reported for all
don't push out what the session's own project has on its task. Every note is made up.

Usage: python3 tests/hosts/briefing.py MOULT
"""
import json, os, pty, re, subprocess, sys, tempfile

MOULT = os.path.abspath(sys.argv[1])
LONG = "Hang the brushes on the line behind the shed until the evening, and rinse them in the lower basin. " * 6
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:900]}"))
    bad += not good


def typed(env, *args):
    """A command of the user's, at a terminal, with the code that it shows."""
    pid, end = pty.fork()
    if pid == 0:
        os.execve(MOULT, [MOULT, *args], env)
    seen, done = "", 0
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
            done = len(seen)
            os.write(end, (wait[2] or "").encode() + b"\n")
    os.close(end)
    assert os.waitpid(pid, 0)[1] == 0, seen


def main():
    with tempfile.TemporaryDirectory() as base:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": base, "MOULT_DIR": base + "/store"}

        def run(*args, name="calm-egret", project="mill", given=""):
            done = subprocess.run([MOULT, *args], env=env | {"MOULT_SESSION": name, "MOULT_PROJECT": project}, input=given, capture_output=True, text=True, timeout=60)
            assert done.returncode == 0, (args, done)
            return done.stdout

        def brief(name, project="mill", **more):
            rows = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "moult_context", "arguments": {"task": "mend the sluice"} | more}}]
            out = run("mcp", name=name, project=project, given="".join(json.dumps(row) + "\n" for row in rows))
            return json.loads(out.splitlines()[1])["result"]["content"][0]["text"]

        run("init")
        run("remember", "--kind", "permission", "--quote", "not at noon", "Never open the sluice at noon. " + LONG, name="brown-owl", project="barn")
        for n in range(11):
            run("remember", "--kind", "rule", f"Shed rule number {n}. {LONG}", name="brown-owl", project="barn")
        run("remember", "--kind", "rule", "--scope", "project:mill", "Grease the sluice by hand.", name="red-kite")
        for n in range(10):
            run("remember", "--kind", "fact", f"The barn has {n} new lamps.", name="brown-owl", project="barn")
        for n in range(4):
            run("remember", "--kind", "fact", "--scope", "project:mill", f"Sluice gate {n} sticks in frost.")
        # The second look of a session: the welcome for a new one is made up in another way.
        for turn in ("first", "second"):
            said = brief("calm-egret")
            check(f"{turn} look: all four notes of the project on the task are there", said.count("sticks in frost") == 4, said)
            check(f"{turn} look: so is what was reported in the project", "Grease the sluice by hand." in said, said)
            check(f"{turn} look: of the others' reports the one that fits the task is there, and some more", "Never open the sluice at noon." in said and 1 <= said.count("Shed rule number") <= 6, said)
            check(f"{turn} look: and the rest are named", re.search(r"reported \d+/13", said) and "Not shown: #" in said, said)
        small = brief("calm-egret", budget=200)
        check("in a small briefing the report that fits the task is named among the first two", "Never open" not in small and re.search(r"Not shown: (#13 )?#1 ", small), small)
        check("and a search finds it", run("search", "sluice noon").startswith("#1 permission reported "))
        wide = brief("calm-egret", budget=10000)
        check("with room for all, all are shown", "reported 13/13" in wide and wide.count("Shed rule number") == 11, wide[-400:])
        # The user's own words, in the same crowd: about 2,700 bytes of the 5,000 there are.
        for n in range(4):
            typed(env | {"MOULT_SESSION": "calm-egret", "MOULT_PROJECT": "mill"}, "rule", f"The miller's rule {n}. {LONG[:500]}End of rule {n}.")
        for turn, name in (("a new session", "grey-goose"), ("one that looked before", "calm-egret")):
            said = brief(name)
            own = said.split("\n## ")[0]
            check(f"{turn}: the user's own rules come first and whole", said.startswith("## The user's rules") and all(f"The miller's rule {n}." in own and f"End of rule {n}." in own for n in range(4)) and "the user's 4/4" in said, said)
            check(f"{turn}: and the project's notes are still there", "sticks in frost" in said, said)
        said = brief("calm-egret", budget=950)
        check("they have all the room before others' reports, not half of it: in a small briefing all four are still whole", "the user's 4/4" in said and all(f"End of rule {n}." in said for n in range(4)) and len(said) < 3800, said)
        # What the user wrote that is no rule, for a session that never looked, in a project
        # with more open questions than fit.
        env["MOULT_DIR"] = base + "/other"
        run("init")
        for n in range(3):
            run("remember", "--kind", "rule", f"Shed rule number {n}. {LONG}", name="brown-owl", project="barn")
        noted = run("remember", "--kind", "fact", "The mill belongs to three sisters.", name="brown-owl", project="barn").strip("#\n")
        typed(env | {"MOULT_SESSION": "brown-owl", "MOULT_PROJECT": "barn"}, "confirm", noted)
        check("control: a fact that the user confirmed", " fact user " in run("get", noted) + run("search", "three sisters"), run("search", "three sisters"))
        for n in range(60):
            run("remember", "--kind", "question", "--scope", "project:mill", f"Who has greased wheel {n} of the mill with goose fat? {LONG}", name="red-kite")
        said = brief("grey-goose", task="paint the fence")
        check("control: there is more of the project than fits", 5 < said.count("Who has greased wheel") < 60, said)
        check("what the user confirmed and is no rule stands before the project's news", "The mill belongs to three sisters." in said, said)
        # More of everything than fits: who gets how much of the room.
        def crowd(folder, news):
            env["MOULT_DIR"] = base + folder
            run("init")
            for n in range(12):
                run("remember", "--kind", "rule", f"Shed rule number {n}. {LONG}", name="brown-owl", project="barn")
            for n in range(news):
                run("remember", "--kind", "question", f"Who painted door {n} of the barn? {LONG}", name="brown-owl", project="barn")
                run("remember", "--kind", "question", "--scope", "project:mill", f"Who has greased wheel {n} of the mill? {LONG}", name="red-kite")
            said = brief("grey-goose", task="polish a mirror")
            check("control: no note fits the task", "hits 0/0" in said, said)
            return said, said.count("Shed rule number"), said.count("Who has greased wheel"), said.count("Who painted door")

        said, reports, near, far = crowd("/third", 40)
        check("control: nothing fits whole", reports < 12 and near < 40 and far < 40, (reports, near, far))
        check("others' reports take half of the room and no more", sum(len(part) for part in said.split("\n## ") if "Shed rule number" in part) < 3200 and near >= 8, (reports, near, far, said))
        check("the project's own news stands before that of others", near >= 8 and far <= 1, (reports, near, far))
        said, alone, _, _ = crowd("/fourth", 0)
        check("without any news the reports get the other half too", alone >= reports + 2, (reports, alone, said))
        # A program that gives all its conversations one name: what the one before stored is the
        # session's own, and so neither news nor open.
        env["MOULT_DIR"] = base + "/fifth"
        run("init")
        run("remember", "--kind", "status", "The big kettle boils after 17 minutes.")
        for task in ("", " "):
            said = brief("calm-egret", task=task)
            check("control: without a task the note isn't shown", "17 minutes" not in said and "hits 0/0" in said, said)
            check("and it is said that none was looked up, and how to", "You gave no task" in said and "moult_search" in said, said)
        said = brief("calm-egret", task="how long the big kettle takes")
        check("with one it is there, and nothing is said of that", "17 minutes" in said and "You gave no task" not in said, said)
        check("nor if nothing fits a task", "You gave no task" not in brief("calm-egret", task="polish a mirror"))
    print("FAILED" if bad else "PASS")
    return 1 if bad else 0


sys.exit(main())
