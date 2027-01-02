"""`moult update`: only a whole release of a newer Moult takes its place, only a person can start it, and there is always a way back."""
import fcntl
import gzip
import io
import json
import os
import platform
import pty
import random
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import zlib
from pathlib import Path

from history import confirm, run

MAC = platform.system() == "Darwin"
HERE, OTHER = ("macos-arm64", "linux-x86_64") if MAC else ("linux-x86_64", "macos-arm64")
NEWER = "9.9.9"


def release(program, version=NEWER, system=HERE, files=None):
    """A release file as tools/pack.py makes it, or with other files in it."""
    readme = f"Moult {version} for {system}.\nRun ./moult setup to get started.\n".encode()
    files = files(program, readme) if files else [("moult", program, 0o755), ("LICENSE", b"MIT\n", 0o644), ("README", readme, 0o644)]
    plain = io.BytesIO()
    with tarfile.open(fileobj=plain, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data, mode in files:
            member = tarfile.TarInfo(name)
            if isinstance(data, str):
                member.type, member.linkname = tarfile.SYMTYPE, data
                archive.addfile(member)
            else:
                member.size, member.mode = len(data), mode
                archive.addfile(member, io.BytesIO(data))
    return gzip.compress(plain.getvalue(), 1, mtime=0)


def same(data, good):
    """Whether another unpacker finds the very same bytes in both."""
    try:
        return gzip.decompress(data) == gzip.decompress(good)
    except (OSError, EOFError, zlib.error):
        return False


class Terminal:
    """A person at a terminal. The archive comes in through a pipe, as from curl, or is named."""

    def __init__(self, *words, archive=None):
        self.seen = ""
        self.pid, self.end = pty.fork()
        if self.pid == 0:
            if archive:
                source, sink = os.pipe()
                if os.fork() == 0:
                    os.close(source)
                    data = Path(archive).read_bytes()
                    try:
                        while data:
                            data = data[os.write(sink, data):]
                    except OSError:
                        pass
                    os._exit(0)
                os.close(sink)
                os.dup2(source, 0)
            os.execv(words[0], words)

    def until(self, what):
        while not re.search(what, self.seen):
            try:
                part = os.read(self.end, 65536)
            except OSError:
                part = b""
            if not part:
                return False
            self.seen += part.decode(errors="replace").replace("\r", "")
        return True

    def type(self, text):
        os.write(self.end, text.encode() + b"\n")

    def done(self):
        self.until(r"(?!)")
        os.close(self.end)
        return os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])


def update(moult, *words, archive=None, code=None):
    there = Terminal(str(moult), "update", *map(str, words), archive=archive)
    if there.until(r"Type (\d+) to agree: "):
        there.type(code or re.search(r"Type (\d+) to agree: ", there.seen)[1])
    return there.done(), there.seen


def version(moult):
    return run(str(moult), "--version").strip().removeprefix("moult ")


class Place:
    """A folder with Moult in it, a store with a note, and a newer release."""

    def __init__(self, moult, root, name):
        self.bin = root / name / "bin"
        self.bin.mkdir(parents=True)
        self.moult, self.store = self.bin / "moult", root / name / "store"
        shutil.copy2(moult, self.moult)
        self.moult.chmod(0o755)
        self.old, self.was = version(moult), self.moult.read_bytes()
        assert self.was.count(self.old.encode()) == 1, "the version stands once in the program"
        newer = root / name / "newer"
        newer.write_bytes(self.was.replace(self.old.encode(), NEWER.encode()))
        newer.chmod(0o755)
        if MAC:
            subprocess.run(["codesign", "-f", "-s", "-", str(newer)], check=True, capture_output=True)
        self.newer = newer.read_bytes()
        self.file = root / name / "moult.tar.gz"
        self.file.write_bytes(release(self.newer))
        self.before = Path(f"{self.store}.before")
        os.environ["MOULT_DIR"] = str(self.store)
        run(str(self.moult), "init")
        self.note = run(str(self.moult), "remember", "--kind", "log", "The nightjar sails at nine.").strip().lstrip("#")

    def is_as_before(self):
        assert self.moult.read_bytes() == self.was and [one.name for one in self.bin.iterdir()] == ["moult"], sorted(self.bin.iterdir())
        assert not list(self.store.parent.glob("store.before*")), "no copy without an update"


def there_and_back(moult, root):
    """Through a pipe and from a file: the newer one is in place, the notes are copied, and --back goes back and forward."""
    for way in ("pipe", "file"):
        at = Place(moult, root, way)
        said = run(str(at.moult), "update")
        assert f"curl -fsSL https://github.com/papaonlegs/moult/releases/latest/download/moult-{HERE}.tar.gz | moult update" in said, said
        at.is_as_before()
        code, seen = update(at.moult, *([at.file] if way == "file" else []), archive=at.file if way == "pipe" else None)
        assert code == 0 and f"Moult {NEWER} is in place of {at.old}" in seen and "came whole" in seen and "genuine" not in seen, seen
        assert at.moult.read_bytes() == at.newer and version(at.moult) == NEWER and at.moult.stat().st_mode & 0o777 == 0o755
        assert sorted(one.name for one in at.bin.iterdir()) == [f".moult-before-{at.old}", "moult"]
        assert at.before.stat().st_mode & 0o777 == 0o700
        os.environ["MOULT_DIR"] = str(at.before)
        assert "nightjar" in run(str(at.moult), "get", at.note) and "is whole: 1 notes" in run(str(at.moult), "doctor")
        os.environ["MOULT_DIR"] = str(root / way / "again")
        confirm(str(at.moult), "restore", str(at.before))
        assert "nightjar" in run(str(at.moult), "get", at.note)
        os.environ["MOULT_DIR"] = str(at.store)
        for now, then in ((at.old, NEWER), (NEWER, at.old)):
            code, seen = update(at.moult, "--back")
            assert code == 0 and version(at.moult) == now and sorted(one.name for one in at.bin.iterdir()) == [f".moult-before-{then}", "moult"], seen
            assert "nightjar" in run(str(at.moult), "get", at.note)
        code, seen = update(at.moult, archive=at.file)
        assert code != 0 and "Nothing was changed" in seen, "the same version again: " + seen
        # What a stop at the wrong moment leaves: one from long ago, and this version itself.
        (at.bin / ".moult-before-0.0.1").write_bytes(at.was)
        (at.bin / f".moult-before-{NEWER}").write_bytes(at.newer)
        code, seen = update(at.moult, "--back")
        assert code == 0 and f"Moult {at.old} is in place of {NEWER}" in seen and version(at.moult) == at.old, seen


def refused(moult, root):
    """What isn't a whole release of a newer Moult for this computer changes nothing."""
    at = Place(moult, root, "refused")
    good, dice = at.file.read_bytes(), random.Random(20270102)
    three = lambda program, readme: [("moult", program, 0o755), ("LICENSE", b"MIT\n", 0o644), ("README", readme, 0o644)]
    flipped = lambda place: good[:place] + bytes([good[place] ^ 4]) + good[place + 1:]
    other = b"\x7fELF\2\1\1" + bytes(9) + b"\3\0\x3e\0" if MAC else b"\xcf\xfa\xed\xfe\x0c\0\0\1" + bytes(4) + b"\2\0\0\0"
    wrong = {
        "a page of an error": b"<!DOCTYPE html><title>Not Found</title>",
        "the same version": release(at.was, at.old), "an older one": release(at.was.replace(at.old.encode(), b"0.0.9"), "0.0.9"),
        "another system": release(other + NEWER.encode(), system=OTHER), "another system's program": release(other + NEWER.encode()), "another system's name": release(at.newer, system=OTHER),
        "another version in the program": release(at.was), "no program at all": release(b"#!/bin/sh\necho 9.9.9\n"), "no version": release(at.newer, "9.9"), "a version with a word": release(at.newer, "9.9.9-rc1"),
        "one file more": release(at.newer, files=lambda p, r: three(p, r) + [("extra", b"x", 0o644)]), "two programs": release(at.newer, files=lambda p, r: three(p, r) + [("moult", p, 0o755)]),
        "a link for the program": release(at.newer, files=lambda p, r: [("moult", "/bin/sh", 0)] + three(p, r)[1:]), "no README": release(at.newer, files=lambda p, r: three(p, r)[:2]),
        "a program elsewhere": release(at.newer, files=lambda p, r: [("../moult", p, 0o755)] + three(p, r)[1:]),
        "too long inside": gzip.compress(bytes(33 * 1024 * 1024), 1), "too long": good + bytes(24 * 1024 * 1024), "two files in one": good + good,
        **{f"cut at {place}": good[:place] for place in (1, 5, 11, 600, len(good) // 2, len(good) - 9, len(good) - 1)},
        **{f"a bit at {place}": flipped(place) for place in [0, 2, len(good) - 1, len(good) - 5] + [dice.randrange(20, len(good) - 8) for _ in range(8)]},
    }
    # About one changed bit in 600 unpacks to the same bytes, such as zeros copied from another place.
    wrong = {what: data for what, data in wrong.items() if not (what.startswith("a bit at") and same(data, good))}
    bad = root / "bad.tar.gz"
    for what, data in wrong.items():
        bad.write_bytes(data)
        code, seen = update(at.moult, archive=bad)
        assert code != 0 and "Nothing was changed" in seen and "to agree" not in seen, (what, code, seen)
        at.is_as_before()
    print(f"     {len(wrong)} files refused")
    bad.write_bytes(b"")
    code, seen = update(at.moult, bad)
    assert code != 0 and "Nothing was changed" in seen, seen
    code, seen = update(at.moult, root / "nowhere")
    assert code != 0 and "Nothing was changed" in seen, seen
    code, seen = update(at.moult, "--back")
    assert code != 0 and "Nothing was changed" in seen, seen
    at.is_as_before()


def only_a_person(moult, root):
    """Without a terminal, or with a wrong code, nothing changes; and nothing that an agent is given names the command."""
    at = Place(moult, root, "person")
    for words, given in ((["update"], at.file.read_bytes()), (["update", str(at.file)], b""), (["update", "--back"], b"")):
        done = subprocess.run([str(at.moult), *words], input=given, capture_output=True, start_new_session=True)
        assert done.returncode != 0 and b"Nothing was changed" in done.stderr, done
        at.is_as_before()
    # A terminal, but what is printed goes elsewhere: nobody would see the question.
    hidden = Terminal("/bin/sh", "-c", f"'{at.moult}' update '{at.file}' > '{root}/out'; cat '{at.file}' | '{at.moult}' update > '{root}/out'; echo ended $?")
    hidden.until(r"to agree|ended \d+")
    if "to agree" in hidden.seen:
        os.kill(hidden.pid, signal.SIGKILL)
    hidden.done()
    assert "ended 1" in hidden.seen and "to agree" not in hidden.seen, hidden.seen
    at.is_as_before()
    for code in ("0", "yes", " "):
        ended, seen = update(at.moult, archive=at.file, code=code)
        assert ended != 0 and "the code wasn't typed" in seen, seen
        at.is_as_before()
    asked = "\n".join(json.dumps(one) for one in (
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "moult_context", "arguments": {"task": "update Moult"}}})) + "\n"
    texts = [subprocess.run([str(at.moult), "mcp"], input=asked, text=True, capture_output=True, timeout=60).stdout]
    for hook in ("start", "prompt", "compact"):
        texts.append(subprocess.run([str(at.moult), "hook", hook, "--as", "claude"], input="{}", text=True, capture_output=True, timeout=60).stdout)
    assert "moult_remember" in texts[0] and not any("moult update" in text for text in texts), texts


def places(moult, root):
    """A folder that can't be written to, Homebrew's folder, a link, no store, and two at once."""
    at = Place(moult, root, "places")
    if os.geteuid() != 0:
        at.bin.chmod(0o500)
        code, seen = update(at.moult, archive=at.file)
        at.bin.chmod(0o700)
        assert code != 0 and "Nothing was changed" in seen and "to agree" not in seen, seen
        at.is_as_before()
    cellar = root / "Cellar/moult/1/bin"
    cellar.mkdir(parents=True)
    shutil.copy2(at.moult, cellar / "moult")
    for words in ([], ["--back"], [str(at.file)]):
        code, seen = update(cellar / "moult", *words)
        assert code != 0 and "brew upgrade moult" in seen and [one.name for one in cellar.iterdir()] == ["moult"], seen
    first = Terminal(str(at.moult), "update", str(at.file))
    assert first.until("to agree: ")
    code, seen = update(at.moult, archive=at.file)
    assert code != 0 and "another `moult update` is running" in seen, seen
    first.type("no")
    assert first.done() != 0
    at.is_as_before()
    if not MAC:
        link = root / "link"
        link.symlink_to(at.moult)
        code, seen = update(link, archive=at.file)
        assert code == 0 and link.is_symlink() and version(link) == NEWER and at.moult.read_bytes() == at.newer, seen
    else:
        link = root / "link"
        link.symlink_to(at.moult)
        code, seen = update(link, archive=at.file)
        assert code != 0 and "is a link" in seen and "Nothing was changed" in seen, seen
        at.is_as_before()
        # The name is all it has there. Another program's name has to stop it, and a folder's link is followed.
        other = root / "another/moult"
        other.parent.mkdir()
        other.write_bytes(b"#!/bin/sh\n")
        there = subprocess.run([str(other), "update"], executable=str(at.moult), capture_output=True, text=True)
        assert there.returncode != 0 and "can't tell where this program is" in there.stderr and other.read_bytes() == b"#!/bin/sh\n", there
        cellar.parent.joinpath("opt").symlink_to(cellar)
        code, seen = update(cellar.parent / "opt/moult", archive=at.file)
        assert code != 0 and "brew upgrade moult" in seen and "is a link" not in seen, seen
    os.environ["MOULT_DIR"] = str(root / "no-store")
    other = root / "other"
    other.mkdir()
    shutil.copy2(moult, other / "moult")
    code, seen = update(other / "moult", archive=at.file)
    assert code == 0 and "no notes to copy" in seen and version(other / "moult") == NEWER and not list(root.glob("no-store*")), seen


def purged(moult, root):
    """A purge takes the copy away, also one that is being made at that moment; a folder of the user's with that name stays."""
    at = Place(moult, root, "purged")
    assert update(at.moult, archive=at.file)[0] == 0 and at.before.exists()
    confirm(str(at.moult), "purge", at.note)
    assert not list(at.store.parent.glob("store.before*"))
    (root / "gates.md").write_text("\n\n".join(f"Gate {n} of the weir was looked at on day {n} by the keeper." for n in range(1500)) + "\n")
    run(str(at.moult), "import", str(root / "gates.md"))
    dice, held, tries = random.Random(20270102), 0, 0
    while held < 12 and tries < 80:
        tries += 1
        at.moult.write_bytes(at.was)
        word = f"Nightjar-{tries}-{dice.randrange(10**6)}"
        number = run(str(at.moult), "remember", "--kind", "log", f"The {word} sails.").strip().lstrip("#")
        there = Terminal(str(at.moult), "update", str(at.file))
        assert there.until(r"Type (\d+) to agree: ")
        there.type(re.search(r"Type (\d+) to agree: ", there.seen)[1])
        # Every second time as soon as the copy's folder is there, the others at any moment.
        start = time.monotonic()
        if tries % 2:
            while not Path(f"{at.before}-new").exists() and time.monotonic() < start + 1:
                pass
        else:
            time.sleep(dice.uniform(0, 0.15))
        os.kill(there.pid, signal.SIGSTOP)
        free = True
        for name in ("store.lock", "store.gate"):
            with open(at.store / name) as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    free = False
        if free:
            held += 1
            confirm(str(moult), "purge", number)
        os.kill(there.pid, signal.SIGCONT)
        code = there.done()
        assert code == 0 or "Nothing was changed" in there.seen, there.seen
        if free:
            left = [str(one) for folder in at.store.parent.glob("store.before*") for one in folder.rglob("*") if one.is_file() and word.encode() in one.read_bytes()]
            assert not left, f"try {tries}, stop {held}: the purged text is in {left}"
    assert held == 12, f"only {held} of {tries} tries were stopped without the store in hand"
    # Names so long that the copy, or what lies beside it, has no room for its own.
    for long in (238, 241, 245, 251):
        os.environ["MOULT_DIR"] = str(root / ("n" * long))
        run(moult, "init")
        confirm(moult, "purge", run(moult, "remember", "--kind", "log", "The nightjar sails.").strip().lstrip("#"))
        assert "nightjar" not in run(moult, "list")
    os.environ["MOULT_DIR"] = str(at.store)
    shutil.rmtree(at.before, ignore_errors=True)
    at.before.mkdir()
    (at.before / "mine.txt").write_text("the user's")
    at.moult.write_bytes(at.was)
    code, seen = update(at.moult, archive=at.file)
    assert code != 0 and "Nothing was changed" in seen and at.moult.read_bytes() == at.was, seen
    number = run(str(at.moult), "remember", "--kind", "log", "The heron waits.").strip().lstrip("#")
    confirm(str(at.moult), "purge", number)
    assert (at.before / "mine.txt").read_text() == "the user's"


def killed(moult, root):
    """Killed at any moment: there is always a whole Moult, the old or the new one, and the next update works."""
    at = Place(moult, root, "killed")
    dice, seen = random.Random(7), {at.old: 0, NEWER: 0}
    for turn in range(30):
        at.moult.write_bytes(at.was)
        at.moult.chmod(0o755)
        there = Terminal(str(at.moult), "update", str(at.file))
        assert there.until(r"Type (\d+) to agree: "), there.seen
        there.type(re.search(r"Type (\d+) to agree: ", there.seen)[1])
        # Every second time early, since a fast machine is done in a few thousandths.
        time.sleep(dice.uniform(0, 0.12 if turn % 2 else 0.012))
        os.kill(there.pid, signal.SIGKILL)
        there.done()
        assert at.moult.read_bytes() in (at.was, at.newer), "half a program"
        seen[version(at.moult)] += 1
        assert "nightjar" in run(str(at.moult), "get", at.note)
    at.moult.write_bytes(at.was)
    code, said = update(at.moult, archive=at.file)
    assert code == 0 and sorted(one.name for one in at.bin.iterdir()) == [f".moult-before-{at.old}", "moult"], said
    assert sorted(one.name for one in at.store.parent.glob("store.before*") if one.name != "store.before.guards") == ["store.before"]
    print(f"     killed before the swap {seen[at.old]} times, after it {seen[NEWER]}")


PARTS = (there_and_back, refused, only_a_person, places, purged, killed)


def main(moult, *only):
    for name in ("MOULT_SESSION", "MOULT_PROJECT"):
        os.environ.pop(name, None)
    with tempfile.TemporaryDirectory() as room:
        for part in PARTS:
            if not only or part.__name__ in only:
                start = time.monotonic()
                part(moult, Path(room).resolve())
                print("ok  ", part.__doc__.splitlines()[0], f"({time.monotonic() - start:.0f} s)", flush=True)
    print("PASS")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), *sys.argv[2:])
