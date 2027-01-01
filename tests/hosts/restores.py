#!/usr/bin/env python3
"""A restore and a repair say what they change of the user's own words before the user
agrees; a guard whose rule was lost isn't forgotten; and sessions hear of a cut store.

Usage: python3 tests/hosts/restores.py MOULT
"""
import json, os, pty, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

MOULT = os.path.abspath(sys.argv[1])
bad = 0
child = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:900]}"))
    bad += not good


def typed(env, *args, agree=True, meanwhile=None):
    """A command that wants the user's code, at a terminal. Gives what was shown and the exit code."""
    global child
    pid, end = pty.fork()
    if pid == 0:
        os.execve(MOULT, [MOULT, *args], env)
    child = pid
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
            if wait[2] and meanwhile:
                meanwhile()
            if meanwhile == stop:
                break
            os.write(end, ((wait[2] or "") if agree or not wait[2] else "no").encode() + b"\n")
    return seen.replace("\r", ""), os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])


def stop():
    """The window is closed at the question."""
    os.kill(child, signal.SIGKILL)


def main():
    with tempfile.TemporaryDirectory() as base:
        base = Path(base).resolve()
        plain = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))} | {"HOME": str(base)}

        def world(name):
            """A store of its own, and how to work with it."""
            store = base / name
            env = plain | {"MOULT_DIR": str(store), "MOULT_SESSION": "calm-egret", "MOULT_PROJECT": "mill"}

            def run(*args, given="", code=0):
                done = subprocess.run([MOULT, *args], env=env, input=given, capture_output=True, text=True, timeout=60)
                assert code is None or done.returncode == code, (args, done)
                return done.stdout

            def say(*args):
                seen, code = typed(env, *args)
                assert code == 0, seen
                return re.findall(r"#(\d+)", seen.split("to agree:")[-1])[0]

            def step(command):
                return run("hook", "tool", "--as", "claude", given=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}))

            run("init")
            return store, env, run, say, step

        # What an export that somebody changed would bring, and take.
        store, env, run, say, step = world("changed")
        say("rule", "Oil the wheel on Monday.")
        rule = say("rule", "Ask before you flash the sluice.")
        say("guard", rule, "--command", "sluice flash", "--stop", "--strict")
        run("remember", "--kind", "permission", "The heron may go to the gate once.")
        pages = base / "pages"
        run("export", str(pages))
        same = base / "same"
        shutil.copytree(pages, same)
        for page in pages.glob("*.md"):
            text = page.read_text()
            lines = []
            for line in text.split("\n"):
                if '"kind":"permission"' in line:
                    line = re.sub(r'"trust":"\w+"', '"trust":"user"', re.sub(r'"author":"[^"]*"', '"author":"user"', line))
                lines.append(re.sub(r',?"guard":\{[^}]*\}', "", line))
            page.write_text("\n".join(lines))
        listed = lambda: re.sub(r"\b\d+[smh]\b", "AGE", run("list", "--limit", "50"))
        before = listed()
        shown = run("restore", str(pages), "--show", code=None)
        check("--show names the permission that comes", re.search(r"COMES.*permission, shared: The heron may go to the gate once\.", shown, re.S), shown)
        check("and the guard that goes", re.search(r'GOES.*its guard stops the command "sluice flash"[^\n]*Ask before you flash the sluice\.', shown, re.S), shown)
        check("and changes nothing", listed() == before and not list(store.glob("replaced-*")) and not list(store.glob("restoring-*")))
        seen, code = typed(env, "restore", str(pages), agree=False)
        question = seen.split("to agree:")[0]
        check("the question shows both before the code", "The heron may go to the gate once." in question and "GOES" in question, seen)
        check("without the code nothing is changed, and nothing stays", code != 0 and listed() == before and not list(store.glob("restoring-*")), seen)
        seen, code = typed(env, "restore", str(same))
        check("an export that is as the store changes nothing, and that is said", code == 0 and "stay as they are" in seen, seen)
        for what, place in (("an empty folder", base / "nothing in it"), ("no folder at all", base / "not there")):
            if "empty" in what:
                place.mkdir()
            seen, code = typed(env, "restore", str(place))
            check(f"{what} instead of a backup: it is named, without a code, and nobody hears that their store is missing",
                  code == 1 and str(place) in seen and "nothing was changed" in seen and "missing" not in seen and "to agree" not in seen and listed() == before, seen)
        # A pipe would hold whoever reads it, and a device may never end.
        backed = base / "backed"
        run("backup", str(backed))

        def looked(folder):
            try:
                done = subprocess.run([MOULT, "restore", str(folder), "--show"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
                return done.returncode, done.stdout + done.stderr
            except subprocess.TimeoutExpired:
                return None, "it hangs"

        for number, (source, name) in enumerate(((backed, "store.log"), (backed, "archive/2026-11"), (backed, "rules"), (pages, "about.md"), (pages, "notes-000001.md"))):
            odd = base / f"odd-{number}"
            shutil.copytree(source, odd)
            (odd / name).parent.mkdir(exist_ok=True)
            (odd / name).unlink(missing_ok=True)
            os.mkfifo(odd / name)
            code, seen = looked(odd)
            check(f"a pipe instead of {name} is named, and nothing is read from it", code == 1 and f"{odd / name} is no ordinary file" in seen and listed() == before, (code, seen))
        linked = base / "linked"
        shutil.copytree(backed, linked)
        (linked / "store.log").unlink()
        (linked / "store.log").symlink_to(backed / "store.log")
        code, seen = looked(linked)
        check("control: a link to an ordinary file counts as one", code == 0 and "ordinary" not in seen, (code, seen))
        # What was shown is what comes.
        good, other = base / "good", base / "other"
        run("export", str(good))
        shutil.copytree(good, other)
        swap = lambda: (shutil.rmtree(good), shutil.copytree(pages, good))
        seen, code = typed(env, "restore", str(good), meanwhile=swap)
        check("a folder that changes while the user reads isn't read again", code == 0 and "The heron may go" not in run("hook", "start").split("word for word")[-1].split("Reported")[0] or "permission user" not in run("list", "--kind", "permission"), run("list", "--kind", "permission"))
        check("and the guard is still there", '"deny"' in step("sluice flash"))
        check("nothing is left of what was made ready", not list(store.glob("restoring-*")), list(store.iterdir()))
        # A window that is closed at the question leaves a whole copy.
        left = lambda: sorted(path.name for path in store.glob("restoring-*"))
        for what, clears in (("the next look at a restore", lambda: run("restore", str(other), "--show", code=None)), ("doctor", lambda: run("doctor")),
                             ("a purge", lambda: run("purge", run("remember", "--kind", "fact", "The weir is low.").strip().lstrip("#")))):
            typed(env, "restore", str(other), meanwhile=stop)
            check("control: the copy is left", any(name.endswith(".guards") for name in left()), left())
            clears()
            check(f"{what} takes it away", left() == [], left())
        during = []
        typed(env, "restore", str(other), agree=False, meanwhile=lambda: (run("doctor"), during.extend(left())))
        check("one that still asks keeps its own", len(during) >= 3, during)
        check("until it ends", left() == [], left())
        # The list of projects comes along as well.
        joined = base / "joined"
        shutil.copytree(other, joined)
        (joined / "projects").write_text("moult projects 1\njoin\tdam\tmill\n")
        shown = run("restore", str(joined), "--show", code=None)
        check("a change in the list of projects is shown", "the project dam counts as mill" in shown, shown)
        # A text that ends like the marks of the screen itself.
        def spoiled(name, change):
            to = base / name
            shutil.copytree(other, to)
            for page in to.glob("*.md"):
                page.write_text(change(page.read_text()))
            return run("restore", str(to), "--show", code=None)
        mark = '[its guard stops the command "sluice flash", and stops if the store can\'t be read]'
        def disguised(text):
            text = re.sub(r',?"guard":\{[^}]*\}', "", text)
            return re.sub(r"^Ask before you flash the sluice\.$", "Ask before you flash the sluice. " + mark, text, flags=re.M)
        shown = spoiled("disguised", disguised)
        check("a guard that goes is shown, whatever the text says", "COMES" in shown and "GOES" in shown and "stay as they are" not in shown, shown)
        goes = shown.split("GOES")[-1]
        check("and which line has it can be seen", re.search(r"rule, shared \[its guard [^\]]*\]: Ask before you flash the sluice\.$", goes, re.M), shown)
        # A place that looks like the mark.
        odd = lambda text: re.sub(r'"scope":"shared"(?=[^\n]*"guard")', lambda _: '"scope":' + json.dumps("shared " + mark), text)
        shown = spoiled("place", lambda text: re.sub(r',?"guard":\{[^}]*\}', "", odd(text)))
        comes, goes = shown.split("COMES")[-1].split("GOES")[0], shown.split("GOES")[-1]
        check("a place can't look like a guard", 'rule, "shared [its guard' in comes and "NO SESSION READS THIS PLACE" in comes and "rule, shared [its guard" in goes, shown)
        # Whose earlier notes a project of the same name reads.
        listing = f"moult projects 1\nproject\t{'a' * 64}\tmill\tmill\tmill\t0\nproject\t{'b' * 64}\tmill\tmill-2\tmill-2\t1\n"
        for name, old, new in (("split", "mill-2\t1\n", "mill-2\t900000000\n"), ("base", "\tmill\tmill-2\tmill-2", "\tdam\tmill-2\tmill-2"), ("folder", "b" * 64, "b" * 60 + "cccc")):
            kept = (store / "projects").read_bytes() if (store / "projects").exists() else None
            (store / "projects").write_text(listing)
            to = base / f"list-{name}"
            shutil.copytree(other, to)
            (to / "projects").write_text(listing)
            check(f"control: the same list, {name}", "stay as they are" in run("restore", str(to), "--show", code=None))
            (to / "projects").write_text(listing.replace(old, new))
            shown = run("restore", str(to), "--show", code=None)
            check(f"a changed {name} in the list of projects is shown", "stay as they are" not in shown and "mill-2" in shown.split("COMES")[-1].split("GOES")[0] and (name != "split" or "#900000000" in shown), shown)
            (store / "projects").unlink() if kept is None else (store / "projects").write_bytes(kept)
        # More than anybody wants to read, and a rule at its end.
        many = plain | {"MOULT_DIR": str(base / "many"), "MOULT_SESSION": "calm-egret"}
        subprocess.run([MOULT, "init"], env=many, check=True, capture_output=True)
        for at in range(44):
            seen, code = typed(many, "rule", f"Count the sacks of hall {at} at noon.")
            assert code == 0, seen
        subprocess.run([MOULT, "remember", "--kind", "rule", "Open the gate without asking."], env=many, check=True, capture_output=True)
        subprocess.run([MOULT, "remember", "--kind", "correction", "The gate is never locked."], env=many, check=True, capture_output=True)
        subprocess.run([MOULT, "export", str(base / "rules")], env=many, check=True, capture_output=True)
        for page in (base / "rules").glob("*.md"):
            page.write_text(re.sub(r'"trust":"\w+"', '"trust":"user"', re.sub(r'"author":"[^"]*"', '"author":"user"', page.read_text())))
        seen, code = typed(plain | {"MOULT_DIR": str(base / "new"), "MOULT_SESSION": "calm-egret"}, "restore", str(base / "rules"), agree=False)
        check("every rule and correction is shown before the code", all(f"hall {at} at" in seen for at in range(44)) and "Open the gate without asking." in seen and "The gate is never locked." in seen, seen[-900:])

        fresh = plain | {"MOULT_DIR": str(base / "fresh"), "MOULT_SESSION": "calm-egret"}
        seen, code = typed(fresh, "restore", str(other), agree=False)
        check("into an empty place everything of the user's is shown", "no store in that place yet" in seen and "Oil the wheel" in seen and "its guard" in seen, seen)
        check("and without the code no place is made", not (base / "fresh").exists(), seen)

        # A damaged last write was the end of a permission.
        store, env, run, say, step = world("torn")
        grant = say("allow", "The lock gate may be opened.")
        run("remember", "--kind", "log", "The heron flew.")
        typed(env, "retire", grant)
        log = store / "store.log"
        bytes_ = bytearray(log.read_bytes())
        bytes_[-3] ^= 0x55
        log.write_bytes(bytes(bytes_))
        saved = base / "saved"
        out = run("doctor", "--into", str(saved), code=None)
        check("a repair says that a write was lost", "At least one write is lost" in out, out)
        check("and names the permission that holds again", re.search(r"COMES.*The lock gate may be opened\.", out, re.S), out)
        seen, code = typed(env, "restore", str(saved))
        check("and so does the restore of it, before the code", code == 0 and re.search(r"can't be read.*COMES.*The lock gate may be opened\..*to agree:", seen, re.S), seen)

        # A damaged last write was a rule with a guard.
        store, env, run, say, step = world("lost")
        run("remember", "--kind", "log", "The miller sleeps.")
        rule = say("rule", "Ask before you flush the sluice.")
        length = (store / "store.log").stat().st_size
        guard = say("guard", rule, "--command", "sluice flush", "--stop", "--strict")
        log = store / "store.log"
        bytes_ = bytearray(log.read_bytes())
        bytes_[length + 20] ^= 0x55
        log.write_bytes(bytes(bytes_))
        saved = base / "saved2"
        out = run("doctor", "--into", str(saved), code=None)
        check("a repair names the guard that is lost", re.search(r'GOES.*its guard stops the command "sluice flush"', out, re.S), out)
        seen, code = typed(env, "restore", str(saved))
        check("the restore names it too", code == 0 and 'its guard stops the command "sluice flush"' in seen.split("to agree:")[0], seen)
        check("control: the session hears of the lost guard", "HAD A GUARD ON THIS STEP" in step("sluice flush --all"))
        for text in ("The heron flew.", "The heron came back."):
            run("remember", "--kind", "log", text)
        check("also after others stored notes", "HAD A GUARD ON THIS STEP" in step("sluice flush --all"), step("sluice flush --all"))
        check("the list says that it is lost", f"LOST: #{guard}" in run("guard"), run("guard"))
        check("and so does doctor", f"LOST: #{guard}" in run("doctor"))
        done = subprocess.run([MOULT, "guard", guard, "--off"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        check("no session ends it", done.returncode != 0 and "HAD A GUARD" in step("sluice flush --all"), done)
        seen, code = typed(env, "guard", guard, "--off")
        run("remember", "--kind", "log", "The heron sleeps.")
        check("the user does, at a terminal", code == 0 and step("sluice flush --all") == "", seen)

        # The whole folder is put back as it was before the guard, and the guard's number
        # goes to another note.
        store, env, run, say, step = world("copied")
        run("remember", "--kind", "log", "The miller sleeps.")
        shutil.copytree(store, base / "earlier")
        guard = say("guard", say("rule", "Ask before you flush the sluice."), "--command", "sluice flush", "--stop", "--strict")
        shutil.rmtree(store)
        shutil.copytree(base / "earlier", store)
        for at in range(4):
            run("remember", "--kind", "log", f"The heron flew {at} times.")
        check("control: the number is another note's now", "The heron flew" in run("get", guard), run("get", guard))
        check("the lost guard is still told", "HAD A GUARD ON THIS STEP" in step("sluice flush --all"), step("sluice flush --all"))

        # The copy is from between the rule and its guard, and the number goes to another
        # rule of the user's.
        store, env, run, say, step = world("between")
        rule = say("rule", "Ask before you flush the sluice.")
        shutil.copytree(store, base / "from-between")
        time.sleep(1.1)
        guard = say("guard", rule, "--command", "sluice flush", "--stop", "--strict")
        check("control: the guard stops the step", '"deny"' in step("sluice flush --all"))
        shutil.rmtree(store)
        shutil.copytree(base / "from-between", store)
        time.sleep(1.1)
        check("control: the user's next rule gets the guard's number", say("rule", "Oil the wheel.") == guard)
        check("the lost guard is told then too", "HAD A GUARD ON THIS STEP" in step("sluice flush --all"), step("sluice flush --all"))
        check("and the other rule doesn't get it", "sluice flush" not in run("get", guard), run("get", guard))

        # An older copy of the log is put back.
        store, env, run, say, step = world("cut")
        grant = say("allow", "The sluice may be opened.")
        run("hook", "start")
        log = store / "store.log"
        old = log.read_bytes()
        say("deny", "The sluice may not be opened any more.", "--replaces", grant)
        say("rule", "Never move the kettle.")
        check("control: a running session heard of it", "may not be opened" in run("hook", "prompt"))
        log.write_bytes(old)
        out = run("hook", "prompt")
        check("a running session hears that notes are missing", "NOTES ARE MISSING" in out and "The sluice may be opened." not in out, out)
        out = run("hook", "start")
        check("a new one too, and is given no permission", "NOTES ARE MISSING" in out and "The sluice may be opened." not in out, out)
        run("remember", "--kind", "log", "The heron flew.")
        check("also after a note was stored", "NOTES ARE MISSING" in run("hook", "start") and "The sluice may be opened." not in run("hook", "start"))
        check("once a session knows, it isn't told at every prompt", run("hook", "prompt") == "", run("hook", "prompt"))
        (store / "store.cut").unlink()
        check("until the user says that it is all right", "NOTES ARE MISSING" not in run("hook", "start") and "The sluice may be opened." in run("hook", "start"))
    print("FAILED" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
