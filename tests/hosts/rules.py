"""No session starts without the user's rules, whatever is busy or broken.

Usage: python3 rules.py MOULT   (a throwaway store; no model)
"""
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import subprocess
import sys
import tempfile
import time

RULE = "Never move the copper kettle."
OWN = "In the mill, oil the big gear first."


def typed(moult, *args):
    """Types the code that the program asks for at a terminal of its own."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(moult, [moult, *args])
    out, sent, end = b"", False, time.monotonic() + 15
    while time.monotonic() < end:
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
        code = re.search(rb"Type (\S+) to agree:", out)
        if code and not sent:
            os.write(fd, code[1] + b"\n")
            sent = True
    os.close(fd)
    assert os.waitpid(pid, 0)[1] == 0, out.decode(errors="replace")


def hook(moult, which, folder, thread, **data):
    data["session_id"] = thread
    begin = time.monotonic()
    done = subprocess.run([moult, "hook", which, "--as", "claude"], cwd=folder, input=json.dumps(data), text=True,
                          capture_output=True, timeout=20, env=dict(os.environ, CLAUDE_CODE_SESSION_ID=thread))
    assert done.returncode == 0, done.stderr
    return done.stdout, time.monotonic() - begin


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room).resolve()
        for name in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_PROJECT_DIR"):
            os.environ.pop(name, None)
        store = root / "store"
        os.environ["MOULT_DIR"] = str(store)
        mill, other = root / "mill", root / "loom"
        for folder in (mill, other):
            (folder / ".git").mkdir(parents=True)
        subprocess.run([moult, "init"], check=True, capture_output=True)
        out, _ = hook(moult, "start", mill, "first")
        typed(moult, "rule", "--trigger", "kettle", RULE)
        typed(moult, "rule", "--scope", "project:mill", OWN)
        out, _ = hook(moult, "start", mill, "second", source="startup")
        assert RULE in out and OWN in out, out

        for state in ("busy", "damaged"):
            registry = store / "projects"
            whole = registry.read_bytes()
            held = None
            if state == "busy":
                held = open(store / "store.lock", "r+")
                fcntl.flock(held, fcntl.LOCK_EX)
            else:
                registry.write_bytes(b"moult projects 1\nnonsense\n")
            try:
                for folder, own in ((mill, True), (other, False)):
                    thread = f"{state}-{folder.name}"
                    out, took = hook(moult, "start", folder, thread, source="startup")
                    assert RULE in out and (OWN in out) == own, (state, folder, out)
                    assert "Moult couldn't tell for certain" in out or "LIST OF PROJECTS" in out, (state, out)
                    assert took < 5, took
                    out, _ = hook(moult, "start", folder, thread, source="compact")
                    assert RULE in out and (OWN in out) == own, (state, folder, out)
                    out, _ = hook(moult, "prompt", folder, thread + "-new")
                    assert RULE in out, (state, folder, out)
                    out, _ = hook(moult, "tool", folder, thread, tool_name="Bash", tool_input={"command": "lift kettle"})
                    assert RULE in out, (state, folder, out)
                    out, _ = hook(moult, "compact", folder, thread)
                    # The rules themselves come whole with the start after it.
                    assert "the first step after it is to renew" in out, (state, folder, out)
            finally:
                if held:
                    held.close()
                registry.write_bytes(whole)
        out, _ = hook(moult, "start", mill, "last", source="startup")
        assert RULE in out and OWN in out and "certain" not in out, out
        list_goes_along(moult, root, mill)
        numbers_pass_over_notes(moult, root)
        hermes_has_no_folder(moult, root)
    print("PASS rules are given whatever is busy or broken")


def list_goes_along(moult, root, mill):
    """After a restore elsewhere each project of one name has its own notes."""
    second = root / "elsewhere" / "mill"
    (second / ".git").mkdir(parents=True)
    hook(moult, "start", second, "of-the-second", source="startup")
    subprocess.run([moult, "remember", "--kind", "fact", "--scope", "project", "The second mill has no gear."],
                   cwd=second, check=True, capture_output=True)
    before = os.environ["MOULT_DIR"]
    names = subprocess.run([moult, "project"], check=True, capture_output=True, text=True).stdout.split()
    assert "mill" in names and "mill-2" in names, names
    for way in ("backup", "export"):
        subprocess.run([moult, way, str(root / way)], check=True, capture_output=True)
        os.environ["MOULT_DIR"] = str(root / ("from-" + way))
        typed(moult, "restore", str(root / way))
        there = subprocess.run([moult, "project"], check=True, capture_output=True, text=True).stdout.split()
        assert there == names, (way, there, names)
        # The second one comes first here, and is still the second.
        out, _ = hook(moult, "start", second, "again", source="startup")
        assert "claude-mill-2" in out, out
        os.environ["MOULT_DIR"] = before


def numbers_pass_over_notes(moult, root):
    """A store from before the list: a second `api` never becomes the real `api-2`."""
    os.environ["MOULT_DIR"] = str(root / "older")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", "--scope", "project:api", "The api door stays shut.")
    typed(moult, "rule", "--scope", "project:api-2", "The api-2 door stays open.")
    typed(moult, "rule", "--scope", "project:api-3", "The api-3 door is red.")
    said = {}
    for place in ("x/api", "y/api", "z/api-2"):
        folder = root / "doors" / place
        (folder / ".git").mkdir(parents=True)
        said[place], _ = hook(moult, "start", folder, place, source="startup")
    assert "api door" in said["x/api"] and "api-2 door" not in said["x/api"], said
    assert "api door" in said["y/api"] and "Moult calls this project api-4, because" in said["y/api"], said
    assert "api-2 door" not in said["y/api"] and "api-3 door" not in said["y/api"], said
    assert "api-2 door" in said["z/api-2"] and "Moult calls" not in said["z/api-2"], said
    # A folder whose name a number has taken meanwhile is told so.
    folder = root / "doors" / "w" / "api-4"
    (folder / ".git").mkdir(parents=True)
    out, _ = hook(moult, "start", folder, "w", source="startup")
    assert "Moult calls this project api-4-2, because another one had the name api-4 first.\n" in out, out


def hermes_has_no_folder(moult, root):
    """Its hooks run in the folder of a program that serves all conversations."""
    os.environ["MOULT_DIR"] = str(root / "hermes")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", RULE)
    typed(moult, "rule", "--scope", "project:hermes-agent", "Only for work on Hermes itself.")
    typed(moult, "rule", "--scope", "project:mill", OWN)
    typed(moult, "allow", "--scope", "project:mill", "In the mill, the sacks may be sold.")
    typed(moult, "allow", "The yard may be swept.")
    typed(moult, "deny", "--scope", "project:mill", "Selling the flour.")

    def is_right(out):
        """Every rule with its project. What is allowed in one project isn't said, as it could seem to hold here."""
        whole = all(words in out for words in (RULE, "Hermes itself", OWN, "yard may be swept", "Selling the flour"))
        assert whole and "#3 is only for the project mill." in out and "#2 is only for the project hermes-agent." in out, out
        assert "#6 is only for the project mill." in out and "[denied]" in out, out
        assert "sacks" not in out and "#4" not in out, out
    install = root / "hermes-agent"
    (install / ".git").mkdir(parents=True)

    def prompt(talk, first, **env):
        data = dict(hook_event_name="pre_llm_call", session_id=talk, cwd=str(install), extra=dict(is_first_turn=first))
        out = subprocess.run([moult, "hook", "prompt", "--as", "hermes"], cwd=install, input=json.dumps(data), text=True,
                             capture_output=True, check=True, timeout=10, env=dict(os.environ, **env)).stdout
        return json.loads(out)["context"] if out.strip() else ""

    for talk in ("one", "two"):
        out = prompt(talk, True)
        is_right(out)
        assert "Call moult_context with your task" in out and "session/hermes" not in out, out
        assert not prompt(talk, False), "nothing is new"
    typed(moult, "rule", "--scope", "project:mill", "The upper gate stays shut.")
    for talk in ("one", "two"):
        out = prompt(talk, False)
        assert "upper gate" in out and "#7 is only for the project mill." in out, f"{talk} doesn't hear of the new rule: {out}"
        assert not prompt(talk, False), "it is told once"
    out = prompt("three", True, MOULT_PROJECT="mill")
    assert OWN in out and "Hermes itself" not in out and "Call moult_context with your task before" not in out, out

    def tools(folder, *calls, words=("mcp", "--as", "hermes")):
        """The answers of a tool server that Hermes starts in this folder."""
        asked = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="hermes", version="1"))),
                 dict(method="notifications/initialized")]
        asked += [dict(id=n + 2, method="tools/call", params=dict(name=name, arguments=arguments)) for n, (name, arguments) in enumerate(calls)]
        out = subprocess.run([moult, *words], cwd=folder, text=True, capture_output=True, timeout=20, check=True,
                             input="".join(json.dumps(dict(jsonrpc="2.0", **one)) + "\n" for one in asked)).stdout
        answers = [json.loads(line) for line in out.splitlines()]
        return [one["result"]["content"][0]["text"] for one in answers if one.get("id", 0) > 1]

    mill = root / "work" / "mill"
    (mill / ".git").mkdir(parents=True)
    (install / "hermes_cli").mkdir()
    note = ("moult_remember", dict(kind="fact", text="The gear has 40 teeth.", scope="project"))
    # The user says which project this Hermes is for.
    home = root / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), PATH=f"{Path(moult).parent}:{os.environ['PATH']}")
    env.pop("HERMES_HOME", None)
    for project in ("other", "mill"):
        subprocess.run([moult, "setup", "hermes", "--yes", "--project", project], env=env, check=True, capture_output=True)
    settings = (home / ".hermes" / "config.yaml").read_text()
    assert settings.count("--project") == 2 and "other" not in settings, settings
    subprocess.run([moult, "setup", "hermes", "--check", "--project", "mill"], env=env, check=True, capture_output=True)
    # Setting it up again keeps the project and says so.
    again = subprocess.run([moult, "setup", "hermes", "--yes"], env=env, check=True, capture_output=True, text=True)
    assert "the project mill stays" in again.stderr and (home / ".hermes" / "config.yaml").read_text() == settings, again
    subprocess.run([moult, "setup", "hermes", "--check"], env=env, check=True, capture_output=True)
    line = shlex.split(json.loads(re.search(r'- command: (".*")', settings).group(1)))
    data = dict(hook_event_name="pre_llm_call", session_id="four", cwd=str(install), extra=dict(is_first_turn=True))
    out = json.loads(subprocess.run(line, cwd=install, input=json.dumps(data), text=True, capture_output=True, check=True).stdout)["context"]
    assert OWN in out and "sacks" in out and "Hermes itself" not in out and "isn't told" not in out, out
    served = json.loads(re.search(r"args: (\[.*\])", settings).group(1))
    out, stored = tools(root, ("moult_context", dict(task="oil the gear")), note, words=served)
    assert OWN in out and "sacks" in out and "Hermes itself" not in out and stored.startswith("Remembered"), (out, stored)
    subprocess.run([moult, "setup", "hermes", "--yes", "--undo"], env=env, check=True, capture_output=True)
    assert "moult" not in (home / ".hermes" / "config.yaml").read_text()
    assert subprocess.run([moult, "setup", "claude", "--project", "mill"], env=env, capture_output=True).returncode == 2
    for folder in (root, install):
        out, stored = tools(folder, ("moult_context", dict(task="oil the gear")), note)
        is_right(out)
        assert "isn't told which project" in out and "no project scope" in stored, (out, stored)
    note = ("moult_remember", dict(kind="fact", text="The wheel has 12 blades.", scope="project"))
    out, stored = tools(mill, ("moult_context", dict(task="oil the gear")), note)
    assert "sacks" in out and "Hermes itself" in out and "isn't told which project" not in out and stored.startswith("Remembered"), (out, stored)

    # What the tools gave and somebody changed since is news at the next prompt, though hook and tools have two names.
    def fact(text): subprocess.run([moult, "remember", "--kind", "fact", "--key", "sluice/port", text], check=True, capture_output=True,
                                   env=dict(os.environ, MOULT_SESSION="claude-mill"))
    fact("The sluice answers on port 3000.")
    prompt("news", True)
    for folder in (root, install):
        assert "sluice" in tools(folder, ("moult_search", dict(query="sluice port")))[0]
        assert not prompt("news", False), "nothing is new"
        fact(f"The sluice answers on another port, says {folder.name}.")
        out = prompt("news", False)
        assert re.search(r"have changed since: #\d+ replaced by #\d+\. Don't go by", out), out
        assert not prompt("news", False), "it is told once"

    # Without the list of projects the rules come all the same, with a warning, and the tools answer.
    registry = Path(os.environ["MOULT_DIR"]) / "projects"
    whole = registry.read_bytes()
    registry.write_bytes(b"moult projects 1\nnonsense\n")
    out = prompt("unread", True)
    assert RULE in out and OWN in out and "LIST OF PROJECTS CAN'T BE READ" in out, out
    out = tools(root, ("moult_context", dict(task="oil the gear")))[0]
    assert RULE in out and OWN in out and "list of projects can't be read" in out, out
    registry.write_bytes(whole)

    # Two projects of one name with a past that they share.
    os.environ["MOULT_DIR"] = str(root / "shared-past")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", "--scope", "project:mill", "The old gate stays shut.")
    typed(moult, "deny", "--scope", "project:mill", "Selling the old sacks.")
    first, second = root / "work" / "mill", root / "far" / "mill"
    (second / ".git").mkdir(parents=True)
    for folder in (first, second):
        assert "old gate" in hook(moult, "start", folder, folder.parent.name, source="startup")[0], folder
    # The user says that they are two; without that the second goes by the rules of the first.
    typed(moult, "project", "apart", "mill-2")

    def both(out, *ids):
        for n in ids:
            assert re.search(rf"#{n} is only for the projects mill(-2)? and mill(-2)?\.", out), (n, out)

    out = prompt("past", True)
    assert "old gate" in out and "old sacks" in out, out
    both(out, 1, 2)
    both(tools(root, ("moult_context", dict(task="gate")))[0], 1, 2)
    typed(moult, "rule", "--scope", "project:mill", "--replaces", "1", "The new gate stays open.")
    typed(moult, "deny", "--scope", "project:mill", "--replaces", "2", "Selling the new sacks.")
    ways = [prompt("past", False), prompt("later", True), tools(root, ("moult_context", dict(task="gate")))[0]]
    for out in ways:
        assert all(words in out for words in ("old gate", "old sacks", "new gate", "new sacks")), out
        assert all(f"#{n} is only for the project {name}." in out for n, name in ((1, "mill-2"), (2, "mill-2"), (3, "mill"), (4, "mill"))), out
        assert "Don't go by" not in out and "ended these" not in out, out
    assert not prompt("past", False), "it is told once"
    # The second mill itself hears nothing either: for it the old ones still hold.
    out, _ = hook(moult, "prompt", second, "far")
    assert "Don't go by" not in out and "ended these" not in out, out
    # Replaced already, it can't be retired any more; a purge ends it in both.
    typed(moult, "purge", "1")
    assert "#1 purged" in prompt("past", False)
    assert "old gate" not in prompt("last", True)

    # With many projects: inside the hook's size, and every rule that has no room is named.
    os.environ["MOULT_DIR"] = str(root / "many")
    subprocess.run([moult, "init"], check=True, capture_output=True)
    typed(moult, "rule", RULE)
    for n in range(2, 42):
        typed(moult, "rule", "--scope", f"project:mill-{n}", f"In mill {n} " + "the gate and the wheel are never moved at night " * 6)
    out = prompt("five", True)
    given = [n for n in range(2, 42) if f"In mill {n} the" in out]
    assert len(out.encode()) < 10000 and RULE in out and 5 < len(given) < 40, (len(out), given)
    assert "for want of room: #" in out and f"and more, {40 - len(given)} in all" in out, out
    assert all(f"#{n} is only for the project mill-{n}." in out for n in given), out
    said = tools(root, ("moult_context", dict(task="oil the gear")))[0]
    assert RULE in said and re.search(r"shown/all: the user's \d+/41", said), said


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
