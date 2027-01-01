"""Exercise the CLI, MCP protocol and hook payloads without a model.

Usage: python3 tests/given/run.py MOULT [unittest options or test names]
Set MOULT_OLD to the verified Linux binary of the latest release, and MOULT_UNGUARDED
to that of 0.4.8, which knows no guards, for the cases with an older program.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import pty
import re
import select
import subprocess
import sys
import tempfile
import time
import unittest


PROGRAM = os.path.abspath(sys.argv.pop(1))
NOTICE = "Notes that you were given have changed since: "
RULE = "Always generate the docs alongside a Trello card post"


class Cases(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Path(directory.name) / "store"
        self.run_moult("a", "init")
        self.hook("b", "start", source="startup")

    def env(self, session):
        return {**os.environ, "MOULT_DIR": str(self.store),
                "MOULT_SESSION": session, "MOULT_PROJECT": "test"}

    def run_moult(self, session, *args, data="", program=PROGRAM, check=True):
        result = subprocess.run(
            [program, *args], input=data, text=True, capture_output=True,
            env=self.env(session), timeout=20,
        )
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def hook(self, session, which="prompt", program="", **data):
        args = ("--as", program) if program else ()
        return self.run_moult(session, "hook", which, *args, data=json.dumps(data))

    def put(self, session, text, *args, program=PROGRAM):
        answer = self.run_moult(session, "remember", "--kind", "fact",
                                *args, text, program=program)
        return int(answer.strip().removeprefix("#"))

    def asked(self, session, *args):
        # The child gets its own controlling terminal in a throwaway store.
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(PROGRAM, [PROGRAM, *args], self.env(session))
        out = b""
        sent = False
        deadline = time.monotonic() + 15
        try:
            while time.monotonic() < deadline:
                if not select.select([fd], [], [], 0.2)[0]:
                    continue
                try:
                    data = os.read(fd, 4096)
                except OSError:
                    break
                if not data:
                    break
                out += data
                if out.endswith(b"Enter shows the next one: "):
                    os.write(fd, b"\n")
                match = re.search(rb"Type (\S+) to agree:", out)
                if match and not sent:
                    os.write(fd, match[1] + b"\n")
                    sent = True
            else:
                os.kill(pid, 9)
        finally:
            os.close(fd)
            _, status = os.waitpid(pid, 0)
        answer = out.decode(errors="replace")
        self.assertTrue(sent, answer)
        self.assertEqual(status, 0, answer)
        return answer

    def mcp(self, session, tool, **arguments):
        requests = [
            {"id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                        "clientInfo": {"name": "given-tests", "version": "1"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/call",
             "params": {"name": "moult_" + tool, "arguments": arguments}},
        ]
        data = "".join(json.dumps({"jsonrpc": "2.0", **r}) + "\n" for r in requests)
        output = self.run_moult(session, "mcp", data=data)
        replies = [json.loads(line) for line in output.splitlines()]
        result = next(reply for reply in replies if reply.get("id") == 2)["result"]
        return "".join(part["text"] for part in result["content"])

    def test_two_sessions(self):
        self.assertEqual(self.put("a", "Staging is on port 3000.", "--key", "staging"), 1)
        self.assertIn("3000", self.run_moult("b", "get", "1"))
        self.assertEqual(self.hook("b"), "")
        self.assertEqual(self.put("a", "Staging is on port 4000.", "--key", "staging"), 2)
        self.assertEqual(
            self.hook("b"),
            NOTICE + "#1 replaced by #2. Don't go by what they said; look them up with moult_get.\n",
        )
        self.assertEqual(self.hook("b"), "")
        self.assertNotIn(NOTICE, self.hook("a"))
        self.assertIn("4000", self.run_moult("b", "now", "staging"))
        self.hook("b", "start", source="compact")
        self.run_moult("a", "withdraw", "2")
        self.assertIn("#2 withdrawn.", self.hook("b"))

    def test_changed_twice_while_idle(self):
        """Who comes back after two changes is led to the newest, not to the one between."""
        for way in ("prompt", "tool"):
            key, old = f"flash/{way}", self.put("a", f"Flash the {way} sluice with amber.", "--key", f"flash/{way}")
            self.assertIn("amber", self.run_moult("b", "get", str(old)))
            self.hook("b")
            middle = self.put("a", f"Flash the {way} sluice with birch.", "--key", key)
            new = self.put("a", f"Flash the {way} sluice with cedar.", "--key", key)
            told = self.hook("b") if way == "prompt" else self.mcp("b", "get", now=key)
            self.assertIn(f"#{old} replaced by #{new}.", told)
            self.assertNotIn(f"#{middle}", told.splitlines()[0])
            self.assertNotIn("birch", told)
            for answer in (self.run_moult("b", "now", key), self.mcp("b", "get", now=key), self.mcp("b", "search", query=f"flash {way} sluice")):
                self.assertIn("cedar", answer)
                self.assertNotIn("birch", answer)
                self.assertNotIn("with amber", answer)

    def test_the_newest_is_gone_too(self):
        """Who is led to the note in its place hears that this one holds no more either."""
        for i, (do, word) in enumerate((("withdraw", "withdrawn"), ("purge", "purged"))):
            key, old = f"bell/{i}", self.put("a", f"Ring bell {i} at noon.", "--key", f"bell/{i}")
            self.assertIn("noon", self.run_moult("b", "get", str(old)))
            self.hook("b")
            new = self.put("a", f"Ring bell {i} at dusk.", "--key", key)
            self.run_moult("a", do, str(new))
            self.assertIn(f"#{old} replaced by #{new} ({word} since).", self.hook("b"))
            self.assertEqual(self.hook("b"), "")

    def test_open_promises_of_one_session(self):
        for session, gate in (("a", "oak"), ("a", "elm"), ("a", "ash"), ("b", "fir")):
            self.run_moult(session, "remember", "--kind", "promise", f"I will oil the {gate} gate.")
        self.run_moult("a", "close", "2")
        self.run_moult("a", "withdraw", "3")
        self.run_moult("a", "remember", "--kind", "question", "Who has the grease?")
        self.put("a", "The grease is amber.")
        owes = self.run_moult("c", "list", "--open", "--author", "a")
        self.assertLess(owes.index("oak"), owes.index("grease?"))
        for other in ("elm", "ash", "fir", "amber"):
            self.assertNotIn(other, owes)
        self.assertIn("fir", self.run_moult("c", "list", "--open"))
        self.assertNotIn("grease", self.run_moult("c", "list", "--open", "--kind", "promise"))
        first = self.run_moult("c", "list", "--open", "--limit", "1")
        self.assertIn("oak", first)
        self.assertNotIn("fir", first)
        for wrong in (("--kind", "fact"), ("--archived", "yes"), ("--from", "x")):
            self.assertEqual(self.run_moult("c", "list", "--open", *wrong, check=False), "")

    def test_open_ones_for_the_user(self):
        self.assertNotIn("Open questions", self.run_moult("c", "status"))
        for to, text in (("user", "May I paint the oak gate?"), ("b", "Is the fir gate yours?"), ("user", "Is the elm gate red?")):
            self.run_moult("a", "remember", "--kind", "question", "--to", to, text)
        self.run_moult("a", "remember", "--kind", "question", "Does the user want the ash gate?")
        self.run_moult("b", "remember", "--kind", "promise", "--to", "user", "I will oil the yew gate.")
        self.run_moult("a", "close", "3")
        mine = self.run_moult("c", "list", "--open", "--to", "user")
        self.assertLess(mine.index("oak"), mine.index("yew"))
        for other in ("fir", "elm", "ash"):
            self.assertNotIn(other, mine)
        self.assertNotIn("yew", self.run_moult("c", "list", "--open", "--to", "user", "--kind", "question"))
        self.assertIn("fir", self.run_moult("c", "list", "--open", "--to", "b"))
        self.assertEqual(self.run_moult("c", "list", "--open", "--to", "nobody"), "")
        self.assertEqual(self.run_moult("c", "list", "--to", "user", check=False), "")
        self.assertIn("Open questions to you: 1 (", self.run_moult("c", "status"))

    def test_disputed_ones(self):
        lamp, bell, rope, sail = (self.put("a", f"The {text}.") for text in ("lamp is amber", "bell is brass", "rope is hemp", "sail is red"))
        nobody = self.run_moult("c", "list", "--disputed")
        self.assertEqual(nobody, "")
        by = [self.put("b", f"The {what} is something else.", "--disputes", str(old)) for what, old in (("rope", rope), ("lamp", lamp), ("bell", bell))]
        found = self.run_moult("c", "list", "--disputed")
        self.assertLess(found.index(f"[disputed by #{by[1]}]"), found.index("bell is brass"))
        self.assertLess(found.index("bell is brass"), found.index("rope is hemp"))
        for other in ("sail", "something else"):
            self.assertNotIn(other, found)
        first = self.run_moult("c", "list", "--disputed", "--limit", "1")
        self.assertIn("lamp is amber", first)
        self.assertNotIn("bell", first)
        self.assertEqual(self.run_moult("c", "list", "--disputed", "--author", "b"), "")
        self.assertEqual(self.run_moult("c", "list", "--disputed", "--kind", "decision"), "")
        # A dispute ends with the note that disputes, and with the one that is disputed.
        self.run_moult("b", "withdraw", str(by[2]))
        self.run_moult("a", "withdraw", str(rope))
        left = self.run_moult("c", "list", "--disputed")
        self.assertIn("lamp is amber", left)
        for other in ("bell", "rope"):
            self.assertNotIn(other, left)
        for wrong in (("--open",), ("--archived",), ("--from", "x"), ("--to", "user")):
            self.assertEqual(self.run_moult("c", "list", "--disputed", *wrong, check=False), "")

    def test_handoff(self):
        self.put("a", "The gate is cobalt.")
        self.assertIn("cobalt", self.mcp("b", "search", query="cobalt"))
        self.put("c", "The gate is gray.", "--disputes", "1")
        reply = self.mcp("b", "get", ids=[2])
        self.assertTrue(reply.startswith(NOTICE + "#1 disputed by #2."), reply)
        self.assertEqual(self.hook("b"), "")
        self.assertNotIn(NOTICE, self.mcp("b", "get", ids=[2]))
        self.run_moult("c", "withdraw", "2")
        self.assertIn("#2 withdrawn.", self.hook("b"))
        self.assertNotIn(NOTICE, self.mcp("b", "get", ids=[1]))

    def test_a_dispute_ends_nothing_of_the_users(self):
        """An agent's dispute never tells another agent not to follow what the user said."""
        gate, sacks, yard, wheel = "The upper gate stays shut.", "Selling the sacks.", "Sweeping the yard.", "The wheel turns left, not right."
        self.asked("a", "rule", gate)
        self.asked("a", "deny", sacks)
        self.asked("a", "allow", yard)
        self.run_moult("a", "remember", "--kind", "correction", wheel)
        self.asked("a", "confirm", "4")
        self.asked("a", "rule", "--trigger", "gate", "Ring before the gate is touched.")
        listed = self.run_moult("b", "list", "--kind", "correction")
        users = [1, 2, 3, int(re.search(r"#(\d+) correction user", listed)[1])]
        texts = [gate, sacks, yard, wheel]
        programs = ("claude", "codex", "gemini", "copilot", "hermes")
        for program in programs:
            first = self.hook("p-" + program, "prompt" if program == "hermes" else "start", program, source="startup",
                              session_id="t", extra={"is_first_turn": True})
            for text in texts:
                self.assertIn(text, first)
        for n in users:
            self.run_moult("b", "get", str(n))
        self.assertIn(gate, self.hook("b"))
        self.assertEqual(self.hook("b"), "")
        doubts = [self.put("fox", f"What #{n} says is over.", "--disputes", str(n)) for n in users]
        holds = "That changes nothing: what the user said still holds, and only the user can change it. Tell the user of the question."
        named = ", ".join(f"#{n} (its note is #{by})" for n, by in zip(users, doubts))

        def is_news(out):
            self.assertIn(holds, out)
            for n, by in zip(users, doubts):
                self.assertIn(f"#{n} (its note is #{by})", out)
            for wrong in ("Don't go by", "disputed", "ended these", "have changed since"):
                self.assertNotIn(wrong, out)

        self.assertEqual(self.hook("b"), f"Another session questions what the user said in {named}. {holds}\n")
        self.assertEqual(self.hook("b"), "")
        for program in programs:
            is_news(self.hook("p-" + program, "prompt", program, session_id="t", extra={"is_first_turn": False}))
        # A session that starts now has the words themselves and the question beside them.
        for program in programs:
            out = self.hook("q-" + program, "prompt" if program == "hermes" else "start", program, source="startup",
                            session_id="u", extra={"is_first_turn": True})
            for text in texts:
                self.assertIn(text, out)
            is_news(out)
        self.assertIn("Ring before", self.hook("b", "tool", "claude", tool_name="Bash", tool_input={"command": "open gate"}))

        def is_marked(out, n, by, text):
            head = next(line for line in out.splitlines() if line.startswith(f"#{n} "))
            self.assertIn(f"[holds; questioned by #{by}, which is for the user to decide]", head)
            self.assertNotIn("disputed", head)
            self.assertIn(text, out)

        context = self.mcp("c", "context", task="gate sacks yard wheel")
        for n, by, text in zip(users, doubts, texts):
            word = text.rstrip(".").split()[-1]
            for out in (context, self.mcp("c", "get", ids=[n]), self.mcp("c", "search", query=word),
                        self.run_moult("c", "get", str(n)), self.run_moult("c", "search", word)):
                is_marked(out, n, by, text)
        # One whose time is over isn't said to hold.
        until = int(time.time()) + 2
        self.asked("a", "rule", "--until", str(until), "The lamp stays lit.")
        lamp = doubts[-1] + 1
        self.put("fox", "The lamp is broken.", "--disputes", str(lamp))
        time.sleep(max(0, until - time.time()) + 0.1)
        self.assertIn(f"[expired] [questioned by #{lamp + 1}, which is for the user to decide]", self.mcp("c", "get", ids=[lamp]))
        # The user's own change still ends a rule, and a session is told so.
        self.asked("a", "retire", "1")
        self.assertIn("#1 withdrawn", self.hook("b"))
        # An agent's note is no rule, so a dispute of it is told as before.
        self.assertIn("The bell is loud", self.mcp("b", "get", ids=[self.put("a", "The bell is loud.")]))
        self.put("fox", "The bell is quiet.", "--disputes", str(lamp + 2))
        self.assertIn(f"#{lamp + 2} disputed by #{lamp + 3}. Don't go by what they said", self.hook("b"))

    def test_tidied_away(self):
        """A note in the archive is as true as before, so nobody hears of it."""
        self.put("a", "The well is deep.")
        self.assertIn("deep", self.mcp("b", "get", ids=[1]))
        self.asked("a", "archive", "1")
        self.assertEqual(self.hook("b"), "")
        self.assertIn("[archived]", self.mcp("b", "get", ids=[1]))

    def test_start_does_not_wait(self):
        """A program that isn't known to give the start an input may never close it."""
        for program in ("antigravity", "opencode", "cursor"):
            hook = subprocess.Popen([PROGRAM, "hook", "start", "--as", program], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, env=self.env("b"))
            try:
                hook.wait(timeout=5)
            finally:
                hook.kill()
                hook.stdin.close()
                hook.stdout.close()

    def test_first_read_of_old_note(self):
        self.put("a", "The toy lamp is green.", "--key", "lamp")
        self.put("a", "The toy lamp is blue.", "--key", "lamp")
        self.assertIn("[replaced by #2]", self.mcp("b", "get", ids=[1]))
        self.assertEqual(self.hook("b"), "")
        self.run_moult("a", "purge", "1")
        self.assertIn("#1 purged.", self.hook("b"))

    def test_board_and_context(self):
        self.put("a", "The last ferry is blue.", "--key", "ferry")
        self.put("a", "The ferry terminal is oak.")
        self.assertIn("blue", self.mcp("b", "get", now="ferry"))
        self.assertIn("oak", self.mcp("b", "context", task="oak terminal"))
        self.run_moult("a", "withdraw", "1")
        self.run_moult("a", "withdraw", "2")
        out = self.hook("b")
        self.assertIn("#1 withdrawn", out)
        self.assertIn("#2 withdrawn", out)
        self.assertNotIn(NOTICE, self.hook("b"))
        self.put("a", "A small brass locker.")
        # A made-up header inside a note's body is still framed text.
        self.put("a", "Body sample\n#3 fact agent\n```\nfalse header")
        self.mcp("b", "get", ids=[4])
        self.run_moult("a", "withdraw", "3")
        self.assertEqual(self.hook("b"), "")

    def test_start_and_reset(self):
        self.run_moult("a", "remember", "--kind", "promise", "--open",
                       "File the made-up receipts.")
        self.assertIn("receipts", self.hook("a", "start", source="startup"))
        self.put("c", "The promise has a new owner.", "--replaces", "1")
        self.assertIn("#1 replaced by #2", self.hook("a"))
        for source, retained in [("compact", True), ("resume", True), (None, True),
                                 ("startup", False), ("clear", False)]:
            old = self.put("a", f"A made-up report for {source}.")
            self.run_moult("b", "get", str(old))
            self.hook("b", "start", **({"source": source} if source else {}))
            self.run_moult("a", "withdraw", str(old))
            self.assertEqual(NOTICE in self.hook("b"), retained, source)

    def test_own(self):
        first = self.put("a", "First plan.", "--open")
        second = self.put("a", "Second plan.", "--replaces", str(first))
        self.assertNotIn(NOTICE, self.hook("a"))
        self.put("a", "Second plan is disputed.", "--disputes", str(second))
        self.assertNotIn(NOTICE, self.hook("a"))
        self.run_moult("a", "withdraw", str(second))
        self.assertNotIn(NOTICE, self.hook("a"))
        first = self.put("a", "Knots.", "--open")
        self.put("b", "Knots are unfastened.", "--replaces", str(first))
        self.assertIn(f"#{first} replaced by", self.hook("a"))

    def test_bounded(self):
        for i in range(1, 15):
            self.put("a", f"Made-up register entry {i}.")
        self.run_moult("b", "list", "--limit", "14")
        for i in range(1, 15):
            self.run_moult("a", "withdraw", str(i))
        out = self.hook("b")
        self.assertEqual(out.count(" withdrawn"), 12, out)
        self.assertIn("and 2 more.", out)
        self.assertEqual(self.hook("b"), "")
        name = hashlib.sha256(b"b").hexdigest()[:32]
        given = self.store / "seen" / (name + ".given")
        self.assertEqual(len(given.read_text().splitlines()), 14)

    def test_given_write_failure(self):
        self.put("a", "The toy checkered flag.")
        name = hashlib.sha256(b"b").hexdigest()[:32]
        given = self.store / "seen" / (name + ".given")
        given.mkdir()
        self.assertIn("checkered flag", self.mcp("b", "get", ids=[1]))
        given.rmdir()
        self.run_moult("a", "withdraw", "1")
        self.assertEqual(self.hook("b"), "")

    def test_concurrent_writers(self):
        self.put("a", "First toy boat.", "--key", "one")
        self.put("c", "Second toy boat.", "--key", "two")
        self.run_moult("b", "get", "1")
        self.run_moult("b", "get", "2")
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            writes = [pool.submit(self.put, who, text, "--key", key)
                      for who, text, key in [("a", "First again.", "one"),
                                             ("c", "Second again.", "two")]]
            ids = {write.result() for write in writes}
        self.assertEqual(ids, {3, 4})
        out = self.hook("b")
        self.assertIn("#1 replaced by", out)
        self.assertIn("#2 replaced by", out)

    def test_interrupted_publication(self):
        self.put("a", "The bridge is orange.", "--key", "bridge")
        self.run_moult("b", "get", "1")
        changes = self.store / "changes"
        old = changes.read_bytes()
        changes.unlink()
        # A writer has committed before it reads this file to compare it.
        os.mkfifo(changes)
        log = self.store / "store.log"
        length = log.stat().st_size
        with subprocess.Popen(
            [PROGRAM, "remember", "--kind", "fact", "--key", "bridge", "The bridge is white."],
            env=self.env("a"), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        ) as writer:
            try:
                deadline = time.monotonic() + 10
                while log.stat().st_size == length and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertGreater(log.stat().st_size, length)
                self.assertIsNone(writer.poll())
            finally:
                writer.kill()
                writer.wait()
                changes.unlink()
                changes.write_bytes(old)
        self.assertIn("#1 replaced by #2", self.hook("b"))
        self.assertEqual(self.hook("b"), "")

    @unittest.skipUnless(os.environ.get("MOULT_OLD"), "no verified release binary")
    def test_old_writer(self):
        self.put("a", "The blue balloon.", "--key", "balloon")
        self.run_moult("b", "get", "1")
        self.put("a", "The orange balloon.", "--key", "balloon",
                 program=os.environ["MOULT_OLD"])
        self.assertIn("#1 replaced by #2", self.hook("b"))
        self.assertEqual(self.hook("b"), "")

    def flashes(self, *more):
        said = self.hook("b", "tool", *more, tool_name="Bash", cwd="/", tool_input={"command": "sluice flash"})
        return json.loads(said)["hookSpecificOutput"].get("permissionDecision") if said else None

    def guarded_and_written(self, program):
        """A guard, and then a note by the older program of a session from before an upgrade."""
        self.asked("a", "rule", "Ask me before you flash the sluice.")
        self.asked("a", "guard", "1", "--command", "sluice flash")
        self.assertEqual(self.flashes("claude"), "ask")
        self.put("a", "The green balloon.", program=program)
        self.assertEqual(self.flashes("claude"), "ask")
        self.assertEqual(self.flashes("codex"), "deny")
        self.assertIn("sluice flash", self.run_moult("a", "guard"))
        listed = Path(str(self.store) + ".guards") / "list"
        return listed, ("", listed.read_text().split("\n")[0] + "\n")

    @unittest.skipUnless(os.environ.get("MOULT_UNGUARDED"), "no verified binary of 0.4.8")
    def test_writer_without_guards(self):
        """It leaves the guards out of the file of the rules, so only the list has them."""
        listed, broken = self.guarded_and_written(os.environ["MOULT_UNGUARDED"])
        # A list that isn't whole is no proof that there is no guard.
        for text in broken:
            listed.write_text(text)
            said = self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "sluice flash"})
            self.assertIn("can't be read", said)
        listed.unlink()
        self.assertIn("can't be read", self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "ls"}))
        self.put("a", "The grey balloon.")
        self.assertEqual(self.flashes("claude"), "ask")

    @unittest.skipUnless(os.environ.get("MOULT_OLD"), "no verified release binary")
    def test_old_writer_leaves_guards(self):
        """From 0.5.0 on it writes them there too, so the step is guarded without the list."""
        listed, broken = self.guarded_and_written(os.environ["MOULT_OLD"])
        for text in broken:
            listed.write_text(text)
            self.assertEqual(self.flashes("claude"), "ask")
            self.assertEqual(self.flashes("codex"), "deny")
        listed.unlink()
        self.assertEqual(self.flashes("claude"), "ask")
        self.assertEqual(self.flashes("codex"), "deny")
        self.put("a", "The grey balloon.")
        self.assertEqual(self.flashes("claude"), "ask")

    def test_guard_answers_in_time(self):
        """A disk that doesn't answer: a pipe that nobody writes to stands in for it."""
        self.asked("a", "rule", "Ask me before you touch the weir.")
        self.asked("a", "guard", "1", "--path", str(Path(os.environ.get("HOME", "/")) / "weir"))
        said = self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "rm ~/weir/gate"})
        self.assertIn('"permissionDecision":"ask"', said.replace(" ", ""))
        listed = Path(str(self.store) + ".guards") / "list"
        listed.unlink()
        os.mkfifo(listed)
        began = time.monotonic()
        said = json.loads(self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "ls"}))
        self.assertLess(time.monotonic() - began, 12)
        self.assertIn("didn't answer in time", said["hookSpecificOutput"]["additionalContext"])

    def test_strict_guard_with_a_store_that_hangs(self):
        """The list beside the store answers, the store doesn't: a pipe for the file of the rules."""
        self.asked("a", "rule", "Never flash the sluice.")
        self.asked("a", "guard", "1", "--command", "sluice flash", "--strict")
        rules = next(path for path in (self.store / "rules", Path(str(self.store) + ".rules")) if path.exists())
        rules.unlink()
        os.mkfifo(rules)
        said = json.loads(self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "sluice flash"}))["hookSpecificOutput"]
        self.assertEqual(said["permissionDecision"], "deny")
        self.assertIn("didn't answer in time", said["permissionDecisionReason"])
        said = json.loads(self.hook("b", "tool", "claude", tool_name="Bash", cwd="/", tool_input={"command": "ls"}))["hookSpecificOutput"]
        self.assertNotIn("permissionDecision", said)

    def test_guard_without_its_list(self):
        """The folder beside the store can't be made: the user hears it at once."""
        self.asked("a", "rule", "Ask me before you flash the sluice.")
        beside = Path(str(self.store) + ".guards")
        beside.write_text("in the way")
        out = self.asked("a", "guard", "1", "--command", "sluice flash")
        self.assertIn("list for the time when the store can't be read is missing", " ".join(str(out).split()))
        self.assertEqual(self.flashes("claude"), "ask")

    def test_damage(self):
        self.put("a", "A toy trail.", "--key", "trail")
        self.run_moult("b", "get", "1")
        self.put("a", "A toy trail, diverted.", "--key", "trail")
        log = self.store / "store.log"
        good = log.read_bytes()
        bad = bytearray(good)
        bad[len(bad) // 2] ^= 4
        log.write_bytes(bad)
        out = self.hook("b")
        self.assertIn("DAMAGED", out)
        self.assertNotIn(NOTICE, out)
        log.write_bytes(good)
        self.run_moult("a", "doctor")
        self.assertIn("#1 replaced by #2", self.hook("b"))

    def test_purge(self):
        secret = "Fictitious chrysanthemum with seven windows."
        self.put("a", secret)
        self.run_moult("b", "get", "1")
        self.run_moult("a", "purge", "1")
        out = self.hook("b")
        self.assertIn("#1 purged.", out)
        self.assertNotIn(secret, out)
        self.assertNotIn(NOTICE, self.hook("a"))
        self.assertNotIn(secret, self.mcp("b", "get", ids=[1]))
        for path in self.store.rglob("*"):
            if path.is_file():
                self.assertNotIn(secret.encode(), path.read_bytes(), path)

    def test_user_records(self):
        self.asked("a", "allow", "The test gate may open.")
        self.hook("b", "start", source="resume")
        self.asked("a", "deny", "--replaces", "1", "The test gate stays shut.")
        out = self.hook("b")
        self.assertIn("The user has ended these themselves", out)
        self.assertIn("#1 replaced by #2", out)
        self.assertLess(out.index("The test gate stays shut"), out.index(NOTICE))
        for out in [self.run_moult("b", "get", "1"), self.mcp("b", "get", ids=[1])]:
            self.assertRegex(out, r"replaced by the user with #2 at \d{4}-")
        self.asked("a", "retire", "2")
        self.assertRegex(self.mcp("b", "get", ids=[2]), r"withdrawn by the user at \d{4}-")
        self.asked("a", "purge", "2")
        self.assertRegex(self.mcp("b", "get", ids=[2]), r"The user purged this record at \d{4}-")

    def test_permission_qualifiers(self):
        expiry = int(time.time()) + 2
        self.asked("a", "allow", "--until", str(expiry), "A toy boat may pass.")
        self.hook("b", "start", source="resume")
        time.sleep(max(0, expiry - time.time()) + 0.1)
        out = self.hook("b")
        self.assertIn("[expired]", out)
        self.assertNotIn("ended these themselves", out)
        self.assertIn("[expired]", self.mcp("b", "get", ids=[1]))
        self.assertEqual(self.hook("b"), "")

        self.asked("a", "allow", "The toy ferry may land.")
        self.hook("b", "prompt")
        used = subprocess.run([PROGRAM, "used", "2"], env=self.env("a"), input="",
                              capture_output=True, text=True, timeout=10)
        self.assertNotEqual(used.returncode, 0, used.stdout)
        self.asked("a", "deny", "The red toy ferry must stay away.")
        out = self.hook("b")
        self.assertIn("[denied]", out)
        self.assertNotIn("ended these themselves", out)
        self.assertNotIn("[withdrawn]", self.run_moult("b", "get", "2"))

    def test_restore_attribution(self):
        backup = str(self.store.parent / "backup")
        self.run_moult("a", "backup", backup)
        self.asked("a", "rule", "The toy rail is closed every Monday.")
        self.hook("b", "start", source="resume")
        self.asked("a", "restore", backup)
        out = self.hook("b")
        self.assertIn("left this session's current rules: #1", out)
        self.assertNotIn("ended these themselves", out)

    def test_standing_rule(self):
        self.asked("a", "rule", "--trigger", "trello", RULE)

        def see(whole):
            for program in ("claude", "codex"):
                start = self.hook("b", "start", program, source="compact")
                if whole:
                    self.assertIn(RULE, start)
                else:
                    self.assertTrue(RULE in start or re.search(r"#1\b", start), start)
                self.assertLessEqual(len(start.encode()), 10_000)
                for name, args in [("mcp__trello__create_card", {"name": "Test"}),
                                   ("Bash", {"command": "curl https://api.trello.com/1/cards"})]:
                    out = self.hook("b", "tool", program, tool_name=name, tool_input=args)
                    self.assertTrue(out, (program, name))
                    payload = json.loads(out)["hookSpecificOutput"]
                    self.assertEqual(payload["hookEventName"], "PreToolUse")
                    self.assertIn(RULE, payload["additionalContext"])
                    self.assertNotIn("permissionDecision", payload)
        see(whole=True)
        for i in range(200):
            self.asked("a", "rule", f"Made-up standing instruction {i}. " + "Move the toy boat. " * 16)
        see(whole=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
