"""How long a call of `moult serve` takes and how much memory it needs, side by side:

    python3 tests/hosts/serve_speed.py MOULT [MOULT]... [--notes N]
"""
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time

from http import Serving, add
from history import run
from sessions import Session

WORDS = "alder birch cedar dogwood elder fir gorse hazel iris juniper kelp larch maple nettle oak pine quince rowan sedge thyme".split()


def text(n):
    """About 700 letters, no two notes alike."""
    out, x = [f"Shelf {n}:"], n + 1
    while sum(map(len, out)) < 600:
        x = x * 1103515245 + 12345 & 0x7FFFFFFF
        out.append(f"{WORDS[x % 20]}{x // 20 % 997}")
    return " ".join(out)


def peak(process):
    return int(re.search(r"VmHWM:\s+(\d+)", Path(f"/proc/{process.pid}/status").read_text())[1]) // 1024


def eight_at_once(it, key):
    said = []
    many = [threading.Thread(target=lambda n=n: said.append(it.tool(key, "moult_search", dict(query=f"{WORDS[n]}{n}"))[0])) for n in range(8)]
    begin = time.perf_counter()
    [one.start() for one in many]
    [one.join() for one in many]
    assert said == [False] * 8, said
    return (time.perf_counter() - begin) * 1000


def measure(moult, key):
    # A server that has read nothing yet, and then eight callers at once.
    it = Serving(moult)
    try:
        cold = f"cold: eight searches at once {eight_at_once(it, key):.0f} ms, at most {peak(it.process)} MB"
    finally:
        it.end()
    it = Serving(moult)
    try:
        def once(name, arguments):
            begin = time.perf_counter()
            wrong, said = it.tool(key, name, arguments)
            assert wrong is False, said
            return (time.perf_counter() - begin) * 1000
        first = once("moult_search", dict(query="alder7"))
        search = [once("moult_search", dict(query=f"{WORDS[n % 20]}{n * 31 % 997}")) for n in range(20)]
        write = [once("moult_remember", dict(kind="log", text=f"Written {time.time_ns()} {n}.")) for n in range(10)]
        together = eight_at_once(it, key)
        return f"first {first:.0f} ms, search {statistics.median(search):.0f} (worst {max(search):.0f}), write {statistics.median(write):.0f}, eight searches at once {together:.0f} ms, at most {peak(it.process)} MB; {cold}"
    finally:
        it.end()


if __name__ == "__main__":
    words = sys.argv[1:]
    count = int(words.pop(words.index("--notes") + 1)) if "--notes" in words else 5000
    programs = [str(Path(word).resolve()) for word in words if word != "--notes"]
    with tempfile.TemporaryDirectory() as room:
        for name in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_CODE_SESSION_ID"):
            os.environ.pop(name, None)
        (Path(room) / "home").mkdir()
        os.environ.update(HOME=f"{room}/home", MOULT_DIR=f"{room}/store")
        run(programs[0], "init")
        seed = Session(programs[0], "seed", Path(room))
        for start in range(0, count, 20):
            notes = [dict(kind="fact", text=text(n)) for n in range(start, min(start + 20, count))]
            seed.tool("moult_remember", **notes[0], more=notes[1:])
        seed.close()
        key = add(programs[0], "clock")
        for turn in range(2):
            for program in programs:
                print(f"{count} notes, {program}: {measure(program, key)}", flush=True)
