#!/usr/bin/env python3
"""The list of credentials is replaced at the worst moment: while the server opens it.

    tests/hosts/swapped.py ./moult

strace holds the server up right before or right after it opens the list, and the
file is replaced in that time. A list that Moult could have written is taken; a
link, or one with a second name, never is. Linux only, and it needs strace; on
GitHub's machines it fails without it, elsewhere it says that it was skipped.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

# Not `import http`: Python has a module of that name.
spec = importlib.util.spec_from_file_location("http_suite", Path(__file__).resolve().with_name("http.py"))
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)
Serving, add = suite.Serving, suite.add

HELD = 0.3


def fresh(listed, text):
    """A new file in the old one's place, as Moult writes it."""
    new = listed.with_name("fresh")
    new.write_bytes(text)
    new.chmod(0o600)
    new.rename(listed)


def link(listed, text):
    """A link in its place, to a file that would be fit by itself."""
    fresh(listed.with_name("elsewhere"), text)
    new = listed.with_name("fresh")
    new.symlink_to(listed.with_name("elsewhere"))
    new.rename(listed)


def second_name(listed, text):
    os.link(listed, listed.with_name("elsewhere"))


def one_look(moult):
    """The server looks twice, so its second look hides a fault in the first. `moult
    remote list` opens the list once: what it shows is what it took."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room)
        for name in [name for name in os.environ if name.startswith("MOULT")]:
            del os.environ[name]
        os.environ.update(MOULT_DIR=str(room / "s"), HOME=str(room))
        subprocess.run([moult, "init"], check=True, capture_output=True)
        add(moult, "mill-agent")
        listed, log = room / "s-http" / "moult-credentials", room / "log"
        text = listed.read_bytes()
        assert text.count(b"mill-agent") == 1
        others = text.replace(b"mill-agent", b"evil-agent")
        for change, wanted, what in ((fresh, "evil-agent", "one look: a new list is taken"),
                                     (link, "unexpected owner, mode or links", "one look: a link isn't followed")):
            for _ in range(8):
                fresh(listed, text)
                log.unlink(missing_ok=True)
                asked = subprocess.Popen(["strace", "-f", "-qq", "-o", str(log), "-P", str(listed), "-e", "trace=openat",
                                          "-e", f"inject=openat:delay_enter={int(HELD * 1e6)}", moult, "remote", "list"],
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                time.sleep(HELD / 2)
                assert asked.poll() is None, "it was over before the list was replaced"
                change(listed, others)
                said = asked.communicate(timeout=15)[0]
                assert wanted in said and "mill-agent" not in said, (what, said)
                assert change is fresh or "evil-agent" not in said, (what, said)
                opened = log.read_text().count("openat(")
                assert opened < 2, "it opened the list more than once, so this shows less than it says"
                # On a busy machine strace may begin after the change, and sees nothing.
                if opened:
                    break
            else:
                raise AssertionError("strace never saw the list being opened")
            print("ok  ", what)


def main(moult):
    if sys.platform != "linux" or not shutil.which("strace"):
        if os.environ.get("GITHUB_ACTIONS"):
            sys.exit("FAIL: strace isn't here")
        print("SKIPPED: it needs Linux and strace")
        return
    one_look(moult)
    cases = [("enter", fresh, 200, "a new list, put there before it was opened, is taken"),
             ("exit", fresh, 200, "a list that was replaced after it was opened is still read"),
             ("enter", link, 503, "a link, put there before it was opened, is refused"),
             ("exit", link, 503, "a link, put there after it was opened, is refused at the next look in the same request"),
             ("exit", second_name, 503, "a list that gets a second name is refused")]
    for when, change, wanted, what in cases:
        with tempfile.TemporaryDirectory() as room:
            room = Path(room)
            for name in [name for name in os.environ if name.startswith("MOULT")]:
                del os.environ[name]
            os.environ.update(MOULT_DIR=str(room / "s"), HOME=str(room))
            subprocess.run([moult, "init"], check=True, capture_output=True)
            key = add(moult, "mill-agent")
            listed, log = room / "s-http" / "moult-credentials", room / "log"
            text = listed.read_bytes()
            slow = room / "slow"
            slow.write_text(f"#!/bin/sh\nexec strace -f -qq -o '{log}' -P '{listed}' -e trace=openat "
                            f"-e inject=openat:delay_{when}={int(HELD * 1e6)} '{moult}' \"$@\"\n")
            slow.chmod(0o700)
            it = Serving(str(slow))
            child = subprocess.run(["pgrep", "-P", str(it.process.pid)], capture_output=True, text=True).stdout.split()
            try:
                # Undisturbed it answers, and is held up.
                began = time.monotonic()
                assert it.ask("/hook/claude/start", b"", key)[0] == 200, it.complaints()
                assert time.monotonic() - began > HELD, "the server wasn't held up, so this shows nothing"
                said = []
                asking = threading.Thread(target=lambda: said.append(it.ask("/hook/claude/start", b"", key)))
                asking.start()
                time.sleep(HELD / 2)
                assert not said, "it was over before the list was replaced"
                change(listed, text)
                asking.join(15)
                assert said and said[0][0] == wanted, (what, said, it.complaints())
                if change is link:
                    # And from then on, too: the link is still there.
                    assert it.ask("/hook/claude/start", b"", key)[0] == 503, what
                print("ok  ", what)
            finally:
                # strace keeps a signal to itself, so the server gets it.
                for one in child:
                    os.kill(int(one), 15)
                it.process.wait(10)
    print(f"PASS: {len(cases) + 2} groups")


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
