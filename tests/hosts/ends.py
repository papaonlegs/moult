"""moult serve --end-after-purge: ends after a purge or a restore, and after nothing else.

    python3 tests/hosts/ends.py MOULT            the checks, side by side
    python3 tests/hosts/ends.py MOULT PART       one of them
    python3 tests/hosts/ends.py MOULT REPEATS    so many purges and restores, each time started again
"""
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time

from history import confirm, run

# Loaded by its path: its name is one of the standard library's too.
import importlib.util

spec = importlib.util.spec_from_file_location("over_http", Path(__file__).with_name("http.py"))
http = importlib.util.module_from_spec(spec)
spec.loader.exec_module(http)
passed = http.passed


def number(text):
    return re.search(r"#(\d+)", text)[1]


def note(moult, text):
    return number(run(moult, "remember", "--kind", "fact", text))


def ended(it, within):
    """Whether the server ends by itself in this time, with the exit code 0."""
    try:
        out, _ = it.process.communicate(timeout=within)
    except subprocess.TimeoutExpired:
        return False
    assert it.process.returncode == 0 and "so the server ends" in out, (it.process.returncode, out, it.complaints())
    return True


def snapshot(store):
    about = (store / "store.snap").stat() if (store / "store.snap").exists() else None
    return about and (about.st_ino, about.st_mtime_ns)


def ordinary(moult, it, key, store):
    """What others write, tidy away, bring back, mend and look at never ends the server."""
    seen = {snapshot(store)}
    faults = []

    def write(who):
        try:
            for n in range(100):
                run(moult, "remember", "--kind", "log", f"Writer {who} wound bobbin {n}. " + "The loom goes on. " * 440)
                seen.add(snapshot(store))
        except Exception as why:
            faults.append(repr(why)[:300])
    writers = [threading.Thread(target=write, args=(who,)) for who in range(3)]
    [one.start() for one in writers]
    old = note(moult, "The treadle is of ash.")
    confirm(moult, "archive", old)
    run(moult, "remember", "--kind", "correction", "--replaces", note(moult, "The reel is ochre."), "The reel is umber.")
    confirm(moult, "rule", "Oil the loom on Mondays.")
    confirm(moult, "unarchive", old)
    confirm(moult, "archive", old)
    [one.join() for one in writers]
    assert not faults, faults
    run(moult, "forget")
    run(moult, "doctor")
    run(moult, "backup", str(store.parent / "aside"))
    may = store.stat().st_mode & 0o777
    store.chmod(0)
    time.sleep(3)
    store.chmod(may)
    time.sleep(4)
    seen.add(snapshot(store))
    assert len(seen - {None}) >= 2, "no new snapshot came, so this says nothing"
    assert it.process.poll() is None, it.complaints()
    assert "umber" in it.tool(key, "moult_search", dict(query="reel"))[1]
    passed(f"300 notes of others, {len(seen - {None})} snapshots, the archive, a rule, a repair and a locked folder don't end it")


def slow_writer(it, key, text):
    """A request that has been let in and whose body isn't whole yet. Gives a function that sends the rest."""
    body = json.dumps(dict(jsonrpc="2.0", id=7, method="tools/call", params=dict(name="moult_remember", arguments=dict(kind="fact", text=text)))).encode()
    head = (f"POST /mcp HTTP/1.1\r\nHost: {it.address}:{it.port}\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\n"
            f"Authorization: Bearer {key}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()
    line = socket.create_connection((it.address, it.port), timeout=15)
    line.sendall(head + body[:20])

    def rest():
        line.sendall(body[20:])
        out = b""
        while chunk := line.recv(65536):
            out += chunk
        line.close()
        return out.decode()
    return rest


def take_away(moult, how, word, copy):
    mine = note(moult, f"The cellar word is {word} for now.")
    if "archive" in how:
        confirm(moult, "archive", mine)
    time.sleep(0.2)

    def go():
        if how == "restore":
            confirm(moult, "restore", str(copy))
        elif "piece" in how:
            confirm(moult, "purge", mine, "--text", word)
        else:
            confirm(moult, "purge", mine)
    return mine, go


HOWS = ("purge", "a piece", "purge from the archive", "a piece from the archive", "restore")


def says(moult, room, key, copy):
    done = subprocess.run([moult, "serve", "--listen-outside", "192.0.2.7", "--end-after-purge"], text=True, capture_output=True, timeout=10, stdin=subprocess.DEVNULL)
    assert done.returncode and "doesn't go with --listen-outside" in done.stderr, done
    it = http.Serving(moult)
    try:
        out = purge_says(moult, note(moult, "The plain one runs."))
        assert "is running on this store" in out and "start it again" in out, out
    finally:
        it.end()
    assert "is running on this store" not in purge_says(moult, note(moult, "None runs."))
    # A server that can't take the file by which a purge knows it says so, and serves.
    serving = Path(os.environ["MOULT_DIR"] + "-http") / "serving"
    assert serving.is_file() and "serving" not in it.complaints(), it.complaints()
    serving.unlink()
    serving.mkdir()
    it = http.Serving(moult)
    assert it.ask("/hook/claude/start", b"", key)[0] == 200
    it.end()
    assert "can't tell that this server runs" in it.complaints(), it.complaints()
    serving.rmdir()
    del os.environ["INVOCATION_ID"]
    it = http.Serving(moult, "--end-after-purge")
    it.end()
    assert "stays down unless something starts it again" in it.complaints(), it.complaints()
    passed("a purge says that a server is running and what to do, and nothing if there is none; the option warns without systemd")


def others(moult, room, key, copy):
    it = http.Serving(moult, "--end-after-purge")
    try:
        ordinary(moult, it, key, room / "store")
    finally:
        if it.process.poll() is None:
            it.end()


def goes(how):
    def part(moult, room, key, copy):
        word = f"zircon-{len(how)}-marmalade-7731"
        it = http.Serving(moult, "--end-after-purge")
        try:
            assert it.complaints() == "", it.complaints()
            _, go = take_away(moult, how, word, copy)
            # The note is younger than the server, which has shown it to somebody.
            assert "archive" in how or word in it.tool(key, "moult_search", dict(query="cellar word"))[1]
            time.sleep(2)
            assert it.process.poll() is None, it.complaints()
            go()
            assert ended(it, 20), how
            it.begin()
            assert word not in it.tool(key, "moult_search", dict(query="cellar word"))[1]
            assert http.in_memory(it.process, word) == 0, how
            time.sleep(7)
            assert it.process.poll() is None, "it ended a second time"
        finally:
            if it.process.poll() is None:
                it.end()
        passed(f"{how}: it ends once, and the one that is started again doesn't have the text")
    return part


def under_way(moult, room, key, copy):
    it = http.Serving(moult, "--end-after-purge")
    try:
        mine = note(moult, "Made up, to go.")
        time.sleep(5)
        rest = slow_writer(it, key, "The slow note is safe.")
        time.sleep(0.3)
        confirm(moult, "purge", mine)
        time.sleep(3)
        assert it.process.poll() is None, "it didn't wait for the request that was under way"
        answer = rest()
        assert "Remembered as #" in answer, answer
        assert ended(it, 20)
        assert "The slow note is safe." in run(moult, "get", number(answer.split("Remembered as ")[1]))
        try:
            socket.create_connection((it.address, it.port), timeout=2).close()
            raise AssertionError("somebody still listens")
        except ConnectionRefusedError:
            pass
    finally:
        if it.process.poll() is None:
            it.end()
    passed("a request that is under way is finished, stored and answered before the end")


PARTS = dict(says=says, others=others, under_way=under_way, **{how.replace(" ", "_"): goes(how) for how in HOWS})


def alone(moult, which):
    """One part, or so many repeats, with a store and a home of its own."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        for name in [name for name in os.environ if name.startswith("MOULT_") or name == "CLAUDE_CODE_SESSION_ID"]:
            del os.environ[name]
        (room / "home").mkdir()
        os.environ.update(HOME=str(room / "home"), MOULT_DIR=str(room / "store"), INVOCATION_ID="0" * 32)
        run(moult, "init")
        key = http.add(moult, "mill-agent")
        copy = room / "copy"
        note(moult, "The kettle is copper.")
        run(moult, "backup", str(copy))
        if which.isdigit():
            again(moult, key, copy, int(which))
        else:
            PARTS[which](moult, room, key, copy)


def main(moult, which=None):
    if which:
        return alone(moult, which)
    # Side by side: they share nothing, and mostly wait.
    parts = {name: subprocess.Popen([sys.executable, "-B", __file__, moult, name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True) for name in PARTS}
    failed = []
    for name, part in parts.items():
        out, _ = part.communicate()
        print(out, end="")
        if part.returncode or "ok  " not in out:
            failed.append(name)
    if failed:
        sys.exit("FAIL " + ", ".join(failed))
    print(f"PASS {len(parts)} groups on ending after a purge")


def purge_says(moult, mine):
    """What a purge prints at a terminal."""
    import pty
    pid, terminal = pty.fork()
    if pid == 0:
        os.execv(moult, [moult, "purge", mine])
    out, answered = b"", False
    while True:
        try:
            chunk = os.read(terminal, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
        if out.endswith(b"Enter shows the next one: "):
            os.write(terminal, b"\n")
        code = re.search(rb"Type (\d+) to agree:", out)
        if code and not answered:
            os.write(terminal, code[1] + b"\n")
            answered = True
    os.close(terminal)
    assert os.waitpid(pid, 0)[1] == 0, out
    return out.decode()


def again(moult, key, copy, repeats):
    """The server is started again each time, as systemd would, and must be free of the text."""
    it = http.Serving(moult, "--end-after-purge")
    slowest, down = 0.0, 0.0
    try:
        for n in range(repeats):
            how = ("purge", "a piece", "restore", "a piece from the archive")[n % 4]
            word = f"zircon-{n}-marmalade-7731"
            _, go = take_away(moult, how, word, copy)
            assert "archive" in how or word in it.tool(key, "moult_search", dict(query="cellar word"))[1], how
            time.sleep(1.5)
            go()
            began = time.monotonic()
            assert ended(it, 30), (n, how)
            slowest = max(slowest, time.monotonic() - began)
            began = time.monotonic()
            it.begin()
            answer = it.tool(key, "moult_search", dict(query="cellar word"))[1]
            down = max(down, time.monotonic() - began)
            assert word not in answer and http.in_memory(it.process, word) == 0, (n, how)
    finally:
        if it.process.poll() is None:
            it.end()
    print(f"PASS {repeats} purges and restores: each time the server ended, and none that was started again had the text. "
          f"Slowest end {slowest:.1f} s, first answer after the new start at most {down:.2f} s")


main(str(Path(sys.argv[1]).resolve()), *sys.argv[2:3])
