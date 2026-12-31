"""Project splits preserve old reads without pulling in new project notes."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading


def run(*words, cwd=None):
    return subprocess.check_output(words, cwd=cwd, text=True, stdin=subprocess.DEVNULL)


def confirm(*words, cwd=None):
    import pty

    pid, terminal = pty.fork()
    if pid == 0:
        if cwd is not None:
            os.chdir(cwd)
        os.execv(words[0], words)
    output = b""
    answered = False
    try:
        while True:
            try:
                chunk = os.read(terminal, 4096)
            except OSError as error:
                if error.errno != 5:
                    raise
                break
            if not chunk:
                break
            output += chunk
            if output.endswith(b"Enter shows the next one: "):
                os.write(terminal, b"\n")
            code = re.search(rb"Type (\d+) to agree:", output)
            if code and not answered:
                os.write(terminal, code[1] + b"\n")
                answered = True
    finally:
        os.close(terminal)
        _, result = os.waitpid(pid, 0)
    assert answered and result == 0, output.decode()
    return output.decode().replace("\r", "")


@contextmanager
def replacing(listed):
    """Puts the same list in its own place over and over, as each write of a remote note does."""
    whole, stop = listed.read_bytes(), threading.Event()
    scratch = listed.with_name("scratch")

    def replace():
        while not stop.is_set():
            scratch.write_bytes(whole)
            scratch.chmod(0o600)
            scratch.rename(listed)
    worker = threading.Thread(target=replace)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


def tool(moult, repo, name, arguments):
    def wire(ident, method, params):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if ident is not None:
            message["id"] = ident
        return json.dumps(message) + "\n"

    request = wire(1, "initialize", dict(
        protocolVersion="2025-11-25", capabilities={},
        clientInfo=dict(name="project-test", version="1"),
    ))
    request += wire(None, "notifications/initialized", {})
    request += wire(2, "tools/call", dict(name=name, arguments=arguments))
    completed = subprocess.run(
        [moult, "mcp", "--as", "qwen"], cwd=repo, input=request, text=True,
        capture_output=True, check=True, timeout=10,
    )
    replies = [json.loads(line) for line in completed.stdout.splitlines()]
    reply = next(item for item in replies if item.get("id") == 2)
    result = reply["result"]
    assert not result.get("isError"), result
    return "\n".join(part["text"] for part in result["content"])


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        room = Path(room)
        for key in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_PROJECT_DIR"):
            os.environ.pop(key, None)
        os.environ["MOULT_DIR"] = str(room / "store")
        run(moult, "init")
        first, second = (room / part / "mill" for part in ("one", "two"))
        for index, repo in enumerate((first, second)):
            run("git", "init", "-q", str(repo))
            run("git", "-C", str(repo), "remote", "add", "origin",
                f"https://example.invalid/group/repo{index}")
        confirm(moult, "rule", "--scope", "project:mill",
                "Keep the jade hopper shut.")
        confirm(moult, "deny", "--scope", "project:mill",
                "No blue paint on the mill door.")
        # Stored under the name before any folder of it is in the list, so it may be either's.
        run(moult, "remember", "--kind", "fact", "--scope", "project:mill", "--key", "hopper/handle",
            "The hopper handle is copper.", cwd=room)
        tool(moult, first, "moult_context", {})
        tool(moult, second, "moult_context", {})
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Keep the jade hopper shut." in start, start
        assert "from before the two were told apart" in start, start
        assert "Moult calls this project mill-2, because another one had the name mill first." in start, start
        next_start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Moult calls this project" not in next_start, next_start
        later = tool(moult, first, "moult_remember", dict(
            text="The hopper handle has a new guard.", kind="fact", scope="project",
        ))
        assert "#" in later
        search = tool(moult, second, "moult_search", dict(query="hopper"))
        assert "copper" in search and "new guard" not in search, search
        assert "from before the two were told apart" in search, search
        state = tool(moult, second, "moult_get", dict(now="hopper/handle"))
        assert "copper" in state, state
        # The user says that they are two. What is from before stays with both.
        confirm(moult, "project", "apart", "mill-2")
        # For one of the two alone it can't be replaced: the other would lose it.
        for scope in ("project:mill-2", "shared"):
            try:
                confirm(moult, "rule", "--scope", scope, "--replaces", "1", "Keep the jade hopper ajar.")
            except AssertionError as why:
                assert "from before two projects of one name were told apart" in str(why), why
            else:
                raise AssertionError(f"a rule for {scope} took the place of one that holds in both")
        assert "Keep the jade hopper shut." in run(moult, "hook", "start", "--as", "qwen", cwd=first)
        listed = room / "store" / "projects"
        whole = listed.read_bytes()
        listed.write_bytes(b"nonsense\n")
        try:
            confirm(moult, "rule", "--scope", "shared", "--replaces", "1", "Keep the jade hopper ajar.")
        except AssertionError as why:
            assert "list of projects can't be read" in str(why), why
        else:
            raise AssertionError("a rule was replaced although nobody can say whose it is")
        listed.write_bytes(whole)
        confirm(moult, "rule", "--scope", "project:mill", "--replaces", "1",
                "Keep the jade hopper open.")
        confirm(moult, "allow", "--scope", "project:mill", "--replaces", "2",
                "Blue paint is allowed this week.")
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "Keep the jade hopper shut." in start, start
        assert "Keep the jade hopper open." not in start, start
        assert "No blue paint on the mill door." in start and "Blue paint is allowed this week." not in start, start
        summary = tool(moult, second, "moult_context", {})
        assert "Keep the jade hopper shut." in summary, summary
        assert "Keep the jade hopper open." not in summary, summary
        assert "No blue paint on the mill door." in summary and "Blue paint is allowed this week." not in summary, summary

        confirm(moult, "project", "use", "mill", cwd=second)
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-mill" in start and "session/qwen-mill-2" not in start, start
        assert "Keep the jade hopper open." in start, start
        os.environ["MOULT_PROJECT"] = "forced"
        override = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-forced" in override, override
        os.environ.pop("MOULT_PROJECT")
        confirm(moult, "project", "use", "--auto", cwd=second)
        confirm(moult, "project", "rename", "mill-2", "foundry")
        confirm(moult, "rule", "--scope", "project:foundry", "Wear gloves at the cold forge.")
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-foundry" in start, start
        assert "Keep the jade hopper shut." in start, start
        assert "Wear gloves at the cold forge." in start, start
        as_wren = lambda *args: subprocess.check_output([moult, *args], cwd=second, text=True, stdin=subprocess.DEVNULL, env=os.environ | {"MOULT_SESSION": "wren"})
        remember = lambda scope, key, text: re.search(r"#(\d+)", as_wren("remember", "--kind", "status", "--scope", scope, "--key", key, text))[1]
        red = remember("project:foundry", "pr/2", "The hinge is not oiled.")
        away = remember("project:harbor", "pr/2", "The pier has no rail.")
        confirm(moult, "project", "join", "foundry", "mill")
        green = remember("project:mill", "pr/2", "The hinge is oiled.")
        found = as_wren("search", "--everywhere", "hinge oiled")
        assert f"#{green} " in found and f"#{red} " not in found, found
        assert f"#{red}" in as_wren("get", green), as_wren("get", green)
        found = as_wren("search", "--everywhere", "pier rail")
        assert f"#{away} " in found, found
        start = run(moult, "hook", "start", "--as", "qwen", cwd=second)
        assert "session/qwen-mill" in start, start
        assert "Keep the jade hopper open." in start, start
        assert "Keep the jade hopper shut." not in start, start


def a_common_name(moult):
    """Until the user decides, a second folder of a name has the user's rules for the first, as they stand there, and no more."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        store, copy = room / "store", room / "copy-store"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MOULT", "CLAUDE"))}
        os.environ["MOULT_DIR"] = str(store)
        run(moult, "init")
        folder = lambda name: room / name / "mill"
        names = ("one", "two", "three", "four")
        for name in names:
            run("git", "init", "-q", str(folder(name)))
        one, two, three, four = map(folder, names)
        start = lambda at: run(moult, "hook", "start", "--as", "qwen", cwd=at)
        def step(at, command="sluice flush", of=None):
            return subprocess.run([moult, "hook", "tool", "--as", "claude"], cwd=at, env=env | {"MOULT_DIR": str(of or os.environ["MOULT_DIR"])}, text=True,
                                  capture_output=True, input=json.dumps(dict(tool_name="Bash", tool_input=dict(command=command)))).stdout
        stops = lambda at, command="sluice flush": "Ask me before" in step(at, command) and '"permissionDecision":"deny"' in step(at, command).replace(": ", ":")
        def newest():
            return re.findall(r"next #(\d+)", run(moult, "doctor"))[0]
        def own(*words, at=one):
            confirm(moult, *words, cwd=at)
            return str(int(newest()) - 1)

        confirm(moult, "allow", "--scope", "project:mill", "The old gate may stay open.")
        start(one)
        rule = own("rule", "--scope", "project", "Ask me before you flush the sluice.")
        guard = own("guard", rule, "--command", "sluice flush", "--stop", "--strict")
        own("allow", "--scope", "project", "The mill may be painted red.")
        own("deny", "--scope", "project", "No fire in the loft.")
        run(moult, "remember", "--kind", "fact", "--scope", "project", "The mill wheel has nine spokes.", cwd=one)
        run(moult, "remember", "--kind", "rule", "--quote", "sweep it", "--scope", "project", "Sweep the mill floor.", cwd=one)

        said = start(two)
        assert "Moult calls this project mill-2" in said and "moult project join mill-2 mill" in said and "moult project apart mill-2" in said, said
        assert "flush the sluice" in said and "No fire" in said and "old gate" in said and "of the project mill, and in force here until the user says" in said, said
        assert not any(word in said for word in ("painted", "spokes", "Sweep")), said
        assert stops(two) and stops(one), step(two)
        again = start(two)
        assert "Moult calls this project" not in again and "moult project apart" not in again, again
        assert "UNDECIDED: is mill-2" in run(moult, "project") and "UNDECIDED: is mill-2" in run(moult, "doctor")
        for query in ("painted red mill", "wheel spokes mill", "sweep floor mill"):
            found = tool(moult, two, "moult_search", dict(query=query))
            assert not any(word in found for word in ("painted", "spokes", "Sweep")), found
        for name, arguments in (("moult_context", dict(task="paint the mill")), ("moult_search", dict(query="mill"))):
            seen = tool(moult, two, name, arguments)
            assert "painted" not in seen and "spokes" not in seen, seen
        passed("a second folder has the user's rules and refusals of the first, and none of its newer permissions and notes")

        # What the user does in the first one counts in the second.
        later = own("rule", "--scope", "project", "Ask me before you lift the weir.")
        lifted = own("guard", later, "--command", "weir lift", "--stop")
        assert stops(two, "weir lift") and "lift the weir" in start(two)
        changed = own("rule", "--scope", "project", "--replaces", lifted, "Ask me before you lift the upper weir.")
        said = start(two)
        assert "upper weir" in said and "lift the weir" not in said, said
        off = own("guard", guard, "--off")
        assert step(two) == "" or "permissionDecision" not in step(two), step(two)
        assert "permissionDecision" not in step(one), step(one)
        guard = own("guard", off, "--command", "sluice flush", "--stop", "--strict")
        assert stops(two)
        confirm(moult, "retire", changed)
        assert "upper weir" not in start(two)
        try:
            confirm(moult, "rule", "--scope", "project:mill-2", "--replaces", guard, "Flush as you like.")
        except AssertionError:
            pass
        else:
            raise AssertionError("a rule for the second took the place of the first one's")
        confirm(moult, "agents-md", "--mark", guard)
        assert "flush the sluice" in run(moult, "agents-md", cwd=one) and "flush the sluice" not in run(moult, "agents-md", cwd=two)
        passed("a rule or guard that the user adds, changes or ends in the first is so in the second, and stays out of its AGENTS.md")

        # The strict guard stops there too when the notes can't be read.
        kept = {part: (store / part).read_bytes() for part in ("store.log", "rules", "rules.at") if (store / part).exists()}
        for part in kept:
            (store / part).write_bytes(b"nonsense\n")
        assert '"deny"' in step(two), step(two)
        for part, held in kept.items():
            (store / part).write_bytes(held)
        run(moult, "doctor")
        assert stops(two)
        passed("and a strict one stops there when the notes can't be read")

        # A repository that gets an address stays the project that it is.
        run("git", "-C", str(one), "remote", "add", "origin", "https://example.invalid/group/mill.git")
        said = start(one)
        assert "session/qwen-mill-" not in said and "painted red" in said and "Moult calls this project" not in said, said
        run("git", "clone", "-q", str(one), str(room / "clone" / "mill"))
        run("git", "-C", str(room / "clone" / "mill"), "remote", "set-url", "origin", "git@example.invalid:group/mill")
        assert "painted red" in start(room / "clone" / "mill")
        passed("a repository that gets its first address stays the project it is, with its clones")

        # The file with the moments goes along; in a store that has none all is as in 0.6.4.
        run(moult, "backup", str(copy))
        part = store / "projects.apart"
        whole = part.read_bytes()
        assert (copy / "projects.apart").read_bytes() == whole
        part.unlink()
        said = start(two)
        assert "No fire" in said and "painted" in said, said
        # One that can't be read is said, holds every guard and is left as it is.
        text = whole.decode()
        for spoiled in ("nonsense\n", text[:len(text) // 3], text.replace("end\n", ""), text.replace("apart 1", "apart 2"), text.replace("\topen", "\tshut"),
                        text.replace("mill\t", "mill\t9999999\t", 1), text + "more\n"):
            assert spoiled != text
            part.write_text(spoiled)
            assert stops(two) and stops(one), spoiled
            assert "LIST OF PROJECTS" in start(two).upper(), spoiled
            said = run(moult, "doctor")
            assert "projects.apart" in said and "CAN'T BE READ" in said and "THE LIST OF PROJECTS CAN'T" not in said, said
            subprocess.run([moult, "hook", "start", "--as", "qwen"], cwd=four, capture_output=True)
            subprocess.run([moult, "project", "apart", "mill-2"], stdin=subprocess.DEVNULL, capture_output=True)
            assert part.read_text() == spoiled, part.read_text()
        part.write_bytes(whole)
        assert "painted" not in start(two) and "CAN'T BE READ" not in run(moult, "doctor")
        passed("the file beside the list goes along, and one that can't be read is said and left as it is")

        # The user decides.
        confirm(moult, "project", "apart", "mill-2")
        said = start(two)
        assert "flush" not in said and "No fire" not in said and "old gate" in said, said
        assert step(two) == "" and stops(one), step(two)
        assert "UNDECIDED" not in run(moult, "project") + run(moult, "doctor")
        assert subprocess.run([moult, "project", "apart", "mill-2"], stdin=subprocess.DEVNULL, capture_output=True).returncode != 0
        start(three)
        assert stops(three)
        assert subprocess.run([moult, "project", "apart", "mill-3"], stdin=subprocess.DEVNULL, capture_output=True).returncode != 0 and stops(three)
        confirm(moult, "project", "join", "mill-3", "mill")
        assert "painted red" in start(three) and stops(three) and "UNDECIDED" not in run(moult, "project")
        passed("the user's word at the terminal ends it, one way or the other")

        # A restore shows the decision that it takes back.
        shown = subprocess.run([moult, "restore", str(copy), "--show"], cwd=room, text=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
        comes, goes = shown.split("COMES")[-1].split("GOES")[0], shown.split("GOES")[-1]
        assert "until you decide" in comes and "project of its own" in goes, shown
        os.environ["MOULT_DIR"] = str(copy)
        assert "UNDECIDED: is mill-2" in run(moult, "project") and stops(two)
        start(four)
        assert stops(four)
        passed("a copy of the store knows it too")


def what_comes_back(moult):
    """`apart` shows the rules that end and the older ones that hold again, before the code."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        os.environ["MOULT_DIR"] = str(room / "store")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        one, two = room / "one" / "mill", room / "two" / "mill"
        for at in (one, two):
            run("git", "init", "-q", str(at))
        start = lambda at: run(moult, "hook", "start", "--as", "qwen", cwd=at)
        step = lambda at, command: subprocess.run([moult, "hook", "tool", "--as", "claude"], cwd=at, env=env, text=True, capture_output=True,
                                                  input=json.dumps(dict(tool_name="Bash", tool_input=dict(command=command)))).stdout
        run(moult, "init")
        confirm(moult, "rule", "--scope", "project:mill", "Ask me before you flush the old sluice.")
        confirm(moult, "guard", "1", "--command", "sluice flush", "--stop")
        confirm(moult, "deny", "--scope", "project:mill", "No fire in the old loft.")
        confirm(moult, "rule", "--scope", "project:mill", "Sweep the floor.")
        start(one)
        confirm(moult, "rule", "--scope", "project:mill", "--replaces", "2", "Ask me before you flush the new sluice.")
        confirm(moult, "deny", "--scope", "project:mill", "--replaces", "3", "No fire in the new loft.")
        said = start(two)
        assert "new sluice" in said and "new loft" in said and "the old" not in said and "Sweep" in said and "deny" not in step(two, "sluice flush"), said
        asked = confirm(moult, "project", "apart", "mill-2").split("to agree:")[0]
        assert "THESE HOLD THERE AGAIN" in asked, asked
        ends, returns = asked.split("THESE HOLD THERE AGAIN")
        assert "new sluice" in ends and "new loft" in ends and "the old" not in ends, asked
        assert "old sluice" in returns and "old loft" in returns and "new sluice" not in returns and "Sweep" not in asked, asked
        said = start(two)
        assert "old sluice" in said and "old loft" in said and "the new" not in said and "Sweep" in said, said
        assert "deny" in step(two, "sluice flush") and "deny" not in step(one, "sluice flush")
        passed("before the code the user sees which rules end there and which older ones hold again")


def two_that_wait(moult):
    """Of two projects that were joined while both waited, one word decides."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        os.environ["MOULT_DIR"] = str(room / "store")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        step = lambda at, command: subprocess.run([moult, "hook", "tool", "--as", "claude"], cwd=at, env=env, text=True, capture_output=True,
                                                  input=json.dumps(dict(tool_name="Bash", tool_input=dict(command=command)))).stdout
        run(moult, "init")
        places = {}
        for name in ("one/mill", "two/mill", "three/mill", "one/dam", "two/dam", "one/pond", "one/weir"):
            places[name] = room / name
            run("git", "init", "-q", str(room / name))
            run(moult, "hook", "start", "--as", "qwen", cwd=room / name)
        for name, command in (("mill", "sluice flush"), ("dam", "weir lift")):
            confirm(moult, "rule", "--scope", f"project:{name}", f"Ask me before a {command}.")
            confirm(moult, "guard", str(int(re.findall(r"next #(\d+)", run(moult, "doctor"))[0]) - 1), "--command", command, "--stop")

        # Both of the same name.
        confirm(moult, "project", "join", "mill-3", "mill-2")
        said = run(moult, "project")
        assert said.count("UNDECIDED") == 2 and "is mill-2 the same project as mill?" in said and "is mill-3" not in said, said
        assert "deny" in step(places["two/mill"], "sluice flush") and "deny" in step(places["three/mill"], "sluice flush")
        asked = confirm(moult, "project", "apart", "mill-2")
        assert "before a sluice flush" in asked and "What was stored for mill before #" in asked, asked
        assert "deny" not in step(places["two/mill"], "sluice flush") and "deny" not in step(places["three/mill"], "sluice flush")
        assert "deny" in step(places["one/mill"], "sluice flush")
        assert "mill-2" not in run(moult, "project").split("UNDECIDED")[1], run(moult, "project")

        # One that waits was joined to a project that has nothing to wait for.
        confirm(moult, "project", "join", "dam-2", "pond")
        assert "is pond the same project as dam?" in run(moult, "project") and "deny" in step(places["one/pond"], "weir lift")
        asked = confirm(moult, "project", "apart", "pond")
        assert "before a weir lift" in asked and "What was stored for dam before #" in asked, asked
        assert "deny" not in step(places["one/pond"], "weir lift") and "deny" not in step(places["two/dam"], "weir lift")
        assert "UNDECIDED" not in run(moult, "project")
        for name, why in (("weir", "that waits"), ("pond", "its own already"), ("dam-2", "was joined"), ("heron", "doesn't know")):
            said = subprocess.run([moult, "project", "apart", name], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            assert said.returncode != 0 and why in said.stderr, (name, said)
        passed("one word decides for all that were joined to a project")


def another_at_the_place(moult):
    """A repository gets its first address: the same one stays the project, another one at its place doesn't become it."""
    import shutil
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        os.environ["MOULT_DIR"] = str(room / "store")
        start = lambda at: run(moult, "hook", "start", "--as", "qwen", cwd=at)
        run(moult, "init")
        mill, dam = room / "mill", room / "dam"
        for at in (mill, dam):
            run("git", "init", "-q", str(at))
            start(at)
            confirm(moult, "allow", "--scope", "project", f"The {at.name} may be painted red.", cwd=at)
        shutil.rmtree(mill)
        run("git", "init", "-q", str(mill))
        for at in (mill, dam):
            run("git", "-C", str(at), "remote", "add", "origin", f"https://example.invalid/group/{at.name}.git")
        said = start(mill)
        assert "Moult calls this project mill-2" in said and "painted" not in said, said
        assert "dam may be painted" in start(dam) and "Moult calls this project" not in start(dam)
        # One that an older Moult listed gets its mark the next time that it is worked in.
        weir = room / "weir"
        run("git", "init", "-q", str(weir))
        start(weir)
        apart = room / "store" / "projects.apart"
        apart.write_text(re.sub(r"(?m)^weir\t.*\n", "", apart.read_text()))
        confirm(moult, "allow", "--scope", "project", "The weir may be opened.", cwd=weir)
        start(weir)
        run("git", "-C", str(weir), "remote", "add", "origin", "https://example.invalid/group/weir.git")
        assert "weir may be opened" in start(weir) and "Moult calls this project" not in start(weir)
        passed("another repository that comes to lie at the place of one isn't taken for it")


def a_joined_first(moult):
    """The first project of the name was joined to another one before the second folder came."""
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        os.environ["MOULT_DIR"] = str(room / "store")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        mill, dam, far = room / "a" / "mill", room / "a" / "dam", room / "b" / "mill"
        for at in (mill, dam, far):
            run("git", "init", "-q", str(at))
        start = lambda at: run(moult, "hook", "start", "--as", "qwen", cwd=at)
        step = lambda at, command: subprocess.run([moult, "hook", "tool", "--as", "claude"], cwd=at, env=env, text=True, capture_output=True,
                                                  input=json.dumps(dict(tool_name="Bash", tool_input=dict(command=command)))).stdout
        run(moult, "init")
        start(mill)
        start(dam)
        confirm(moult, "rule", "--scope", "project", "Ask me before you flush the sluice.", cwd=mill)
        confirm(moult, "guard", "1", "--command", "sluice flush", "--stop")
        confirm(moult, "project", "join", "mill", "dam")
        confirm(moult, "rule", "--scope", "project", "Ask me before you lift the weir.", cwd=mill)
        confirm(moult, "guard", "3", "--command", "weir lift", "--stop")
        confirm(moult, "allow", "--scope", "project", "The dam may be painted red.", cwd=mill)
        said = start(far)
        assert "flush the sluice" in said and "lift the weir" in said and "painted" not in said, said
        assert "deny" in step(far, "sluice flush") and "deny" in step(far, "weir lift")
        confirm(moult, "project", "join", "mill-2", "mill")
        assert "painted" in start(far) and "deny" in step(far, "weir lift") and "UNDECIDED" not in run(moult, "project")
        passed("it is so too if the first one was joined to another project")

    # Another project was joined to the first one.
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        env["MOULT_DIR"] = os.environ["MOULT_DIR"] = str(room / "store")
        old, mill, far = room / "a" / "old", room / "a" / "mill", room / "b" / "mill"
        for at in (old, mill, far):
            run("git", "init", "-q", str(at))
        run(moult, "init")
        start(old)
        start(mill)
        confirm(moult, "rule", "--scope", "project", "Ask me before you lift the weir.", cwd=old)
        confirm(moult, "guard", "1", "--command", "weir lift", "--stop", "--strict")
        confirm(moult, "allow", "--scope", "project", "The old wheel may be sold.", cwd=old)
        confirm(moult, "project", "join", "old", "mill")
        said = start(far)
        assert "lift the weir" in said and "wheel" not in said and "of the project old" in said, said
        assert "deny" in step(far, "weir lift")
        try:
            confirm(moult, "rule", "--scope", "project:mill-2", "--replaces", "2", "Lift the weir as you like.")
        except AssertionError:
            pass
        else:
            raise AssertionError("a rule for the second took the place of one that was joined to the first")
        kept = {part: (room / "store" / part).read_bytes() for part in ("store.log", "rules")}
        for part in kept:
            (room / "store" / part).write_bytes(b"nonsense\n")
        assert "deny" in step(far, "weir lift"), "the strict guard without the notes"
        for part, held in kept.items():
            (room / "store" / part).write_bytes(held)
        asked = confirm(moult, "project", "apart", "mill-2")
        assert "lift the weir" in asked and "HOLD THERE AGAIN" not in asked and "deny" not in step(far, "weir lift"), asked
        passed("the rules of a project that was joined to the first one hold there too")


def passed(text):
    print("ok  ", text, flush=True)


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
    a_common_name(str(Path(sys.argv[1]).resolve()))
    a_joined_first(str(Path(sys.argv[1]).resolve()))
    what_comes_back(str(Path(sys.argv[1]).resolve()))
    another_at_the_place(str(Path(sys.argv[1]).resolve()))
    two_that_wait(str(Path(sys.argv[1]).resolve()))
