"""What the clearing after a purge leaves in the heap, without chance: tests/forget/run.py FORGET

The program plants a byte in pages of every size, frees them and clears. The first half of
the clearing alone has to leave something, or this test would see nothing; all of it, nothing.
"""
from pathlib import Path
import re
import subprocess
import sys


PLANTED, OTHER = b"\x5c" * 8, re.compile(rb"[^\x5c]")


def left(process):
    """The runs of the planted byte in what the process can write to. The first eight bytes
    of a freed piece belong to the heap."""
    found = []
    with open(f"/proc/{process.pid}/mem", "rb", 0) as memory:
        for line in Path(f"/proc/{process.pid}/maps").read_text().splitlines():
            where, may = line.split()[:2]
            begin, end = (int(part, 16) for part in where.split("-"))
            if may.startswith("rw") and "[v" not in line:
                memory.seek(begin)
                held = memory.read(end - begin)
                assert len(held) == end - begin, line
                at = held.find(PLANTED)
                while at >= 0:
                    other = OTHER.search(held, at)
                    until = other.start() if other else len(held)
                    found.append((begin + at, until - at))
                    at = held.find(PLANTED, until)
    return found


def run(program, part):
    with subprocess.Popen([program, part], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        assert process.stdout.readline() == "planted\n"
        before = left(process)
        process.stdin.write("\n")
        process.stdin.flush()
        assert process.stdout.readline() == "cleared\n"
        after = left(process)
        process.stdin.write("\n")
    assert process.returncode == 0
    size = lambda runs: sum(length for _, length in runs)
    print(f"{part}: {size(before)} bytes planted, {size(after)} left in {len(after)} places", *(f"{at:#x} {length}" for at, length in after[:8]))
    assert size(before) > 1_000_000, "too little was planted to say anything"
    return size(after)


program = str(Path(sys.argv[1]).resolve())
for turn in range(3):
    assert run(program, "sizes") > 0, "the first half alone leaves nothing, so this test shows nothing"
    assert run(program, "all") == 0, "the clearing leaves something of the text that was freed"
print("PASS the clearing leaves nothing in the empty pages of the heap")
