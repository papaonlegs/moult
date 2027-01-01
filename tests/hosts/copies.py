#!/usr/bin/env python3
"""A backup that was killed at any moment is either whole or none at all; folders that
Moult makes for settings are the user's alone; and a search offers only words that the
session can find. Every note is made up. The first part needs strace: on GitHub's
machines it fails without it, elsewhere it says that it was skipped.

Usage: python3 tests/hosts/copies.py MOULT
"""
import fcntl, json, os, pty, re, shutil, signal, stat, subprocess, sys, tempfile, time
from pathlib import Path

MOULT = os.path.abspath(sys.argv[1])
CALLS = ("openat", "renameat2", "renameat", "rename", "mkdir", "mkdirat")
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


def killed(base, env, run):
    """A backup, killed at each call of the system that makes or opens something."""
    if not shutil.which("strace"):
        if os.environ.get("GITHUB_ACTIONS"):
            check("strace is there", False)
        print("skipped: backups that are killed, as strace isn't here")
        return
    for n in range(6):
        run("remember", "--kind", "log", "--scope", "project:mill", f"The weir creaked {n} times.")
    typed(env, "archive", "2")
    (base / "mill" / ".git").mkdir(parents=True)  # a folder that Moult knows as a project
    subprocess.run([MOULT, "hook", "start", "--as", "claude"], env=env, cwd=base / "mill", input="", text=True, check=True, capture_output=True)
    whole = base / "whole"
    run("backup", str(whole))
    names = {p.name for p in whole.iterdir()}
    lists = {n: (whole / n).read_bytes() for n in names if n.startswith("projects")}
    months = {str(p.relative_to(whole)): p.read_bytes() for p in whole.rglob("*") if p.is_file() and p.parent != whole}
    check("control: a whole one has the list of projects and the archive", lists and months, names)
    shown = run("export", str(base / "pages")) and sorted((p.name, p.read_bytes()) for p in (base / "pages").iterdir())
    none = same = 0
    wrong = []
    for call in CALLS:
        for n in range(1, 200):
            to = base / f"{call}-{n}"
            done = subprocess.run(["strace", "-f", "-o", "/dev/null", "-e", f"trace={call}", "-e", f"inject={call}:signal=KILL:when={n}", MOULT, "backup", str(to)],
                                  env=env, capture_output=True, text=True, timeout=60)
            if done.returncode == 0:
                shutil.rmtree(to)
                break
            # What counts is whether a restore would take it.
            said = subprocess.run([MOULT, "restore", str(to), "--show"], env=env, capture_output=True, text=True)
            if said.returncode:
                none += to.exists()
                if to.exists() and not said.stderr.strip():
                    wrong.append((call, n, "refused without a word"))
            else:
                lacks = [k for k, text in {**lists, **months}.items() if not (to / k).is_file() or (to / k).read_bytes() != text]
                pages = base / f"p-{call}-{n}"
                out = subprocess.run([MOULT, "export", str(pages)], env=dict(env, MOULT_DIR=str(to)), capture_output=True, text=True)
                if lacks or out.returncode or len(list(pages.iterdir())) != len(shown):
                    wrong.append((call, n, lacks, out.stderr[-200:]))
                else:
                    same += 1
            shutil.rmtree(to, ignore_errors=True)
    check("control: some that were killed are refused, and some are whole", none > 5 and same > 5, (none, same))
    check("a restore takes no killed backup that lacks a part", not wrong, (len(wrong), wrong[:4]))
    print(f"     {none} were refused, {same} were whole")


def is_locked(path):
    """Whether somebody holds this file, which has to be there."""
    try:
        with open(path) as file:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def step(base, env, args, each):
    """Runs Moult and stops it after each call that makes, opens or locks something; `each`
    is asked at every stop. Gives the exit code, what was said and the number of stops."""
    said = base / "strace.txt"
    said.unlink(missing_ok=True)
    tool = subprocess.Popen(["strace", "-f", "-o", str(said), "-e", "trace=openat,mkdir,mkdirat,flock", "-e", "inject=openat,mkdir,mkdirat,flock:signal=STOP",
                             MOULT, *args], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    child, stops, end = None, 0, time.monotonic() + 120
    while tool.poll() is None and time.monotonic() < end:
        # Each stop is a line of strace's, so that none is passed over.
        lines = [x for x in said.read_text().splitlines() if "--- stopped by SIGSTOP" in x] if said.exists() else []
        if len(lines) <= stops:
            time.sleep(0.001)
            continue
        assert len(lines) == stops + 1, lines[stops:]
        stops += 1
        child = int(lines[-1].split()[0])
        each(stops)
        os.kill(child, signal.SIGCONT)
    if tool.poll() is None and child:
        os.kill(child, signal.SIGKILL)
    return tool.wait(), tool.stdout.read(), stops


def stepped(base, env, run):
    """A restore, stopped step by step. The first time that its lock file is there and
    nobody holds it, another command comes that takes away what stopped restores left."""
    if not shutil.which("strace"):
        if os.environ.get("GITHUB_ACTIONS"):
            check("strace is there", False)
        print("skipped: a restore step by step, as strace isn't here")
        return
    store = Path(env["MOULT_DIR"])
    looked, seen, bare = [], [], []

    def each(stop):
        there = [p for p in store.glob("restoring-*") if p.is_dir() and not p.name.endswith(".guards")]
        seen.extend(there)
        bare.extend((stop, p.name) for p in there if not is_locked(f"{p}.held"))
        if not looked and any(not is_locked(p) for p in store.glob("restoring-*.held")):
            looked.append(stop)
            run("doctor")

    code, out, stops = step(base, env, ["restore", str(base / "whole"), "--show"], each)
    check("control: the restore was seen with its copy, and disturbed before that", len(seen) > 5 and looked, (stops, len(seen), looked))
    check("what a restore makes ready is never there without its lock", not bare, (len(bare), bare[:4]))
    check("and a restore that was disturbed goes on", code == 0, (code, out[-400:]))
    check("it leaves nothing", not list(store.glob("restoring-*")), list(store.glob("restoring-*")))
    print(f"     {stops} stops, {len(seen)} with the copy there, disturbed at stop {looked}")


def renewed(base, env, run):
    """One that looks for leftovers has opened a lock file that nobody held, and before it
    locks it there is a newer one of that name, which a restore holds."""
    if not shutil.which("strace"):
        if os.environ.get("GITHUB_ACTIONS"):
            check("strace is there", False)
        print("skipped: a clean-up step by step, as strace isn't here")
        return
    store = Path(env["MOULT_DIR"])
    ready = store / "restoring-1700000000-1"
    name = Path(f"{ready}.held")
    name.touch()
    kept = []

    def each(_):
        opened = [x for x in (base / "strace.txt").read_text().splitlines() if "openat(" in x and name.name in x]
        if opened and not kept:
            name.unlink()
            kept.append(open(name, "w"))
            fcntl.flock(kept[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
            ready.mkdir()
            (ready / "part").write_text("a copy")

    code, out, stops = step(base, env, ["doctor"], each)
    check("control: the name was given again while the other one looked", kept and code == 0, (stops, code, out[-400:]))
    check("what the newer one made ready stays", (ready / "part").is_file() and name.exists(), sorted(p.name for p in store.iterdir()))
    for file in kept:
        file.close()
    run("doctor")
    check("and goes once nobody holds it", not ready.exists() and not name.exists())


def folders(base):
    """Settings folders that weren't there are made for the user alone."""
    for mask in (0o002, 0o022):
        home = base / f"home-{mask:o}"
        home.mkdir()
        os.chmod(home, 0o755)
        (home / "there").mkdir(mode=0o755)
        env = {"PATH": os.environ["PATH"], "HOME": str(home), "CODEX_HOME": str(home / "there"), "MOULT_DIR": str(base / f"store-{mask:o}")}
        was = os.umask(mask)
        try:
            for program in ("claude", "codex"):
                done = subprocess.run([MOULT, "setup", program, "--yes"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
                assert done.returncode == 0, done
        finally:
            os.umask(was)
        mode = lambda p: oct(stat.S_IMODE(p.stat().st_mode))
        check(f"umask {mask:03o}: a new settings folder is the user's alone", mode(home / ".claude") == "0o700", mode(home / ".claude"))
        check("and one that was there keeps its rights", mode(home / "there") == "0o755" and any((home / "there").iterdir()), mode(home / "there"))


def words(base, run):
    """Words much like those that were asked for come from what the session may find."""
    def search(query, project, **more):
        rows = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "moult_search", "arguments": {"query": query} | more}}]
        out = run("mcp", project=project, given="".join(json.dumps(row) + "\n" for row in rows))
        return json.loads(out.splitlines()[1])["result"]["content"][0]["text"]

    run("remember", "--kind", "fact", "--scope", "project:barn", "The lanterns hang by the door.")
    for n in range(5):
        run("remember", "--kind", "fact", "--scope", "project:barn", f"lanterna{n} lanternb{n} lanternc{n}")
    run("remember", "--kind", "fact", "--scope", "shared", "The lanternfish is painted on the sign.")
    here, there = search("lanternx", "barn"), search("lanternx", "forge")
    check("control: in the project its words are offered", "much like yours" in here and "lantern" in here, here)
    check("elsewhere none of them is", "No note matches" in there and not re.search(r"lantern([abc]\d)?\b", there), there)
    check("but one of a shared note, though fifteen others are more alike", "lanternfish" in there, there)
    # That another project has the very word that was asked for doesn't matter here.
    run("remember", "--kind", "fact", "--scope", "project:forge", "The sluicegate is painted vermilion.")
    alone = search("vermillion", "forge")
    run("remember", "--kind", "fact", "--scope", "project:barn", "The door is painted vermillion.")
    both = search("vermillion", "forge")
    check("control: a word spelled nearly the same is offered", "No note matches" in alone and "vermilion" in alone, alone)
    check("also if a note of another project has the word itself, which isn't offered", both == alone and "vermillion" not in both, both)
    check("asked for everywhere, they are", re.search(r"lantern([abc]\d)?\b", search("lanternx", "forge", everywhere=True)))


def main():
    with tempfile.TemporaryDirectory() as base:
        base = Path(base).resolve()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        env |= {"HOME": str(base), "MOULT_DIR": str(base / "store"), "MOULT_SESSION": "calm-egret"}

        def run(*args, given="", project="mill"):
            done = subprocess.run([MOULT, *args], env=env | {"MOULT_PROJECT": project}, input=given, capture_output=True, text=True, timeout=60)
            assert done.returncode == 0, (args, done)
            return done.stdout

        run("init")
        words(base, run)
        folders(base)
        killed(base, env, run)
        stepped(base, env, run)
        renewed(base, env, run)
    print("FAILED" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
