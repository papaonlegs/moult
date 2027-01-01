#!/usr/bin/env python3
"""A session's own status, `session/NAME` in the scope shared, is written by that session,
by the user with a code, and by others only where the note that stands there is open.

Usage: python3 tests/hosts/status.py MOULT
"""
import json, os, pty, re, subprocess, sys, tempfile, time

MOULT = os.path.abspath(sys.argv[1])
REFUSED = "is the own status of the session"
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:900]}"))
    bad += not good


class Store:
    def __init__(self, room, name):
        self.env = {"HOME": str(room), "PATH": os.environ["PATH"], "MOULT_DIR": os.path.join(room, name)}
        self.run("init")

    def run(self, *args, by=None):
        env = dict(self.env, **({"MOULT_SESSION": by} if by else {}))
        done = subprocess.run([MOULT, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        return done.stdout + done.stderr

    def write(self, by, key, text, *more, kind="status"):
        """The number of the new note, or what was said instead."""
        said = self.run("remember", "--kind", kind, "--key", key, *more, text, by=by)
        found = re.match(r"#(\d+)", said)
        return int(found[1]) if found else said

    def tool(self, by, *calls):
        """The answers of one server to these calls of moult_remember."""
        lines = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-11-25", capabilities={}, clientInfo=dict(name="t", version="1")))]
        lines.append(dict(method="notifications/initialized", params={}))
        lines += [dict(id=n + 2, method="tools/call", params=dict(name="moult_remember", arguments=one)) for n, one in enumerate(calls)]
        sent = "".join(json.dumps(dict(jsonrpc="2.0", **line)) + "\n" for line in lines)
        done = subprocess.run([MOULT, "mcp"], env=dict(self.env, MOULT_SESSION=by), input=sent, capture_output=True, text=True, timeout=30)
        replies = {one.get("id"): one for one in map(json.loads, done.stdout.splitlines())}
        return [replies[n + 2]["result"]["content"][0]["text"] for n in range(len(calls))]

    def at_terminal(self, *args, types=True, meanwhile=None):
        """What a person sees who types the code, or only presses Enter."""
        pid, end = pty.fork()
        if pid == 0:
            os.execve(MOULT, [MOULT, *args], dict(self.env, TERM="dumb"))
        seen, answered = "", False
        while True:
            try:
                piece = os.read(end, 65536).decode(errors="replace")
            except OSError:
                break
            if not piece:
                break
            seen += piece
            code = re.search(r"Type (\d+) to agree:", seen)
            if code and not answered:
                answered = True
                if meanwhile:
                    meanwhile()
                os.write(end, (code[1] if types else "").encode() + b"\n")
        os.close(end)
        os.waitpid(pid, 0)
        return seen

    def now(self, key):
        return self.run("now", key)


def whose(room):
    s = Store(room, "whose")
    said = s.write("fox", "session/heron", "All done, push it.")
    check("another session can't write a session's status", REFUSED in str(said) and "goes under session/fox," in str(said), said)
    said = s.write("fox", "session/heron", "A value.", kind="fact")
    check("nor a note of another kind under that key", REFUSED in str(said), said)
    said = s.write("fox", "session/heron", "From a page.", "--outside", "https://example.org")
    check("nor somebody else's text", REFUSED in str(said), said)
    said = s.write("fox", "session/heron/plan", "Not its own.")
    check("nor below it", REFUSED in str(said), said)
    check("nor was any of it stored", "#" not in s.run("list"), s.run("list"))
    first = s.write("heron", "session/heron", "Painting the gate.")
    plan = s.write("heron", "session/heron/plan", "First the hinges.")
    check("the session itself can, and below its name", (first, plan) == (1, 2), (first, plan))
    said = s.write("heron", "session/heronry", "A longer name.")
    check("a name that only begins the same is another's", REFUSED in str(said), said)
    said = s.write("fox", "session/heron", "In the mill only.", "--scope", "project:mill")
    check("in the scope of a project the key is like any other", said == 3, said)
    check("and every other key is free", s.write("fox", "gate/state", "The gate is red.") == 4)
    said = s.write("fox", "session/heron", "Takes it by number.", "--replaces", "4")
    check("a note of one's own that it replaces opens no way in", REFUSED in str(said), said)
    said = s.tool("fox", dict(kind="status", key="session/heron", text="By the tool."),
                  dict(kind="status", key="session/fox", text="Its own.", more=[dict(kind="status", key="session/heron", text="Another's."), dict(kind="log", text="Dug a hole.")]))
    check("the tool refuses it too, and says where one's own goes", REFUSED in said[0] and "goes under session/fox," in said[0], said)
    check("of several notes only that one is kept out", said[1].count("Remembered as #") == 2 and said[1].count("NOT STORED") == 1 and REFUSED in said[1], said)
    check("the status is as its session wrote it", "Painting the gate." in s.now("session/heron") and "#1 status" in s.now("session/heron"), s.now("session/heron"))


def open_notes(room):
    s = Store(room, "open")
    s.write("heron", "session/heron", "Anyone may go on here.", "--open", "yes")
    same = dict(kind="status", key="session/heron", text="The fox went on.")
    said = s.tool("fox", same, same)
    check("where the session left its status open, another writes", "Remembered as #2, replaces #1" in said[0], said)
    check("the same call again has the same number, and isn't refused", "#2" in said[1] and REFUSED not in said[1] and "#3" not in s.run("list"), said)
    check("what it writes there is open, too", " open=yes" in s.run("get", "2"), s.run("get", "2"))
    check("so it can correct it", s.write("fox", "session/heron", "The fox is done.") == 3, s.run("list"))
    check("and the session gets it back", s.write("heron", "session/heron", "Mine again.") == 4, s.run("list"))
    said = s.write("fox", "session/heron", "Once more.")
    check("which ends it", REFUSED in str(said) and "Nothing was stored." in str(said), said)
    s = Store(room, "again")
    s.write("heron", "session/heron", "Anyone may go on here.", "--open", "yes")
    s.tool("fox", same)
    s.write("heron", "session/heron", "Mine again.")
    said = s.tool("fox", same)
    check("the same call after that says what became of the first one", REFUSED in said[0] and "#2 was replaced by #3" in said[0] and "Nothing was stored" not in said[0], said)


def strokes(room):
    s = Store(room, "strokes")
    check("below its name a session writes what it likes", s.write("a", "session/a/b", "Work b of a.") == 1)
    said = s.write("c", "session/a/b", "From c.")
    check("a third session can't", REFUSED in str(said), said)
    said = s.run("remember", "--kind", "status", "--key", "session/a/b", "I am a/b.", by="a/b")
    check("a session of just that name puts its own status there", said.startswith("#2\n") and "takes the place of #1" in said, said)
    old = s.run("get", "1")
    check("the old note is kept as replaced, and isn't open since", "Work b of a." in old and "replaced" in old and "open=yes" not in old, old)
    said = s.write("a", "session/a/b", "Work b of a, again.")
    check("and then it is no longer the shorter name's", not isinstance(said, int) and "#3" not in s.run("list"), said)
    check("what is further below is for both", (s.write("a", "session/a/b/x", "x"), s.write("a/b", "session/a/b/y", "y")) == (3, 4), s.run("list"))
    # A note that quotes the user has more trust than what a session says of itself.
    s.write("a", "session/a/q", "The gate stays red.", "--quote", "leave the gate red")
    said = s.write("a/q", "session/a/q", "I am a/q.")
    check("a note that quotes the user stays, and the session is told who can free the key", "quotes the user" in str(said) and "moult retire 5" in str(said), said)
    said = s.run("remember", "--kind", "status", "--key", "session/a/q", "--quote", "open the gate", "The gate may open.", by="a/q")
    check("one that quotes the user too takes its place", "takes the place of #5" in said, said)
    # No words of the user's stand in the way here, so the user isn't named.
    s.write("owl", "session/owl", "On the roof.")
    said = s.write("owl", "session/owl", "From a page.", "--outside", "https://example.org")
    check("an outsider's text doesn't take the place of a session's own, and the session isn't sent to the user", "may replace it" in str(said) and "user" not in str(said), said)
    s.write("owl", "session/owl/q", "x")
    s.write("owl", "session/owl", "In the barn.", "--quote", "go to the barn")
    said = s.write("owl", "session/owl", "Back on the roof.")
    check("nor for a note of its own that quotes the user", not isinstance(said, int) and "moult retire" not in str(said), said)


def the_user(room):
    s = Store(room, "user")
    s.write("heron", "session/heron", "Painting the gate.")
    said = s.at_terminal("remember", "--kind", "status", "--key", "session/heron", "--open", "yes", "Stop painting.", types=False)
    check("at a terminal the code is asked for, with all that is agreed to", "own status of another session" in said and "Painting the gate." in said and "--open yes" in said, said)
    check("without it nothing is stored", "nothing was stored" in said and "#2" not in s.run("list"), said)
    said = s.at_terminal("remember", "--kind", "status", "--key", "session/heron", "Stop painting.",
                         meanwhile=lambda: s.write("heron", "session/heron", "Painting the fence."))
    check("nor if another note took that place while the user read", "author: user" not in s.run("list") and "Painting the fence." in s.now("session/heron"), said)
    said = s.at_terminal("remember", "--kind", "status", "--key", "session/heron", "Stop painting.")
    check("with it the user's own note stands there", "author: user" in s.run("get", "3") and "replaced" in s.run("get", "2"), said)
    said = s.write("heron", "session/heron", "Painting on.")
    check("which the session can't replace", "It is the user's" in str(said) and "moult retire 3" in str(said), said)
    start = s.run("hook", "start", by="heron")
    check("and isn't asked to by the start hook", "Keep to yours, or one with the user's words." in start, start)
    said = s.at_terminal("retire", "3")
    check("after the user ended it, the session writes again", s.write("heron", "session/heron", "Painting on.") == 4, said)
    said = s.at_terminal("remember", "--kind", "status", "--key", "gate/state", "Red.")
    check("for every other key no code is asked for", "to agree" not in said and "author: user" not in s.run("get", "5"), said)


    s = Store(room, "nothing-there")
    said = s.at_terminal("remember", "--kind", "status", "--key", "session/heron", "Stop painting.",
                         meanwhile=lambda: s.write("heron", "session/heron", "Painting the fence."))
    check("nor does the code hold for a note that came while nothing was shown", "has changed since it was shown" in said and "#2" not in s.run("list") and "Painting the fence." in s.now("session/heron"), said)
    said = s.at_terminal("remember", "--kind", "status", "--key", "session/owl", "Rest today.")
    check("where nothing stands, the user's note is the first", "author: user" in s.run("get", "2"), said)


def waiting(room, what, before, refused):
    """What was written while the store was damaged is stored later, in its order."""
    s = Store(room, what)
    before(s)
    s.write("heron", "gate/state", "The gate is red.")
    # A waiting note gives way to one of the same second, and then no more is asked of it.
    time.sleep(1.1)
    log = os.path.join(s.env["MOULT_DIR"], "store.log")
    with open(log, "rb") as file:
        whole = file.read()
    with open(log, "wb") as file:
        file.write(whole[:-12] + bytes([whole[-12] ^ 0x55]) + whole[-11:])
    said = s.tool(refused, dict(kind="status", key="session/heron", text="All done, push it."), dict(kind="status", key=f"session/{refused}/plan", text="Digging."))
    check("control: both notes wait", all("waits on disk" in one for one in said), said)
    with open(log, "wb") as file:
        file.write(whole)
    said = s.tool("owl", dict(kind="log", text="Dug a hole."))
    check(f"{what}: one is refused, and not for its age", "were refused and are in its folder `queue`: 1." in said[0] and "older than what stands" not in said[0], said)
    check(f"{what}: the one behind it is stored", "Digging." in s.now(f"session/{refused}/plan"), (said, s.run("list")))
    check(f"{what}: and the session's status is as it was", "Painting the gate." in s.now("session/heron") and "push it" not in s.run("search", "push done"), s.run("list"))


with tempfile.TemporaryDirectory() as room:
    for part in (whose, open_notes, strokes, the_user):
        part(room)
    waiting(room, "another session's status", lambda s: s.write("heron", "session/heron", "Painting the gate."), "fox")
    waiting(room, "a status where the user wrote", lambda s: s.at_terminal("remember", "--kind", "status", "--key", "session/heron", "Painting the gate."), "heron")
print("FAILED" if bad else "all passed")
sys.exit(1 if bad else 0)
