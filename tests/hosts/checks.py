"""The check after a step: what ran against a rule is in the view, what is harmless isn't."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from history import confirm, run

LISTED = r"(?m)^#(\d+) rule[^\n]*\n(?:```\n)?[^\n]*?(push|flash)"
SECRET = "hunter2-Xk93jfQ0aLm"
EVENTS = dict(claude=("PostToolUse", "PostToolUseFailure"), qwen=("PostToolUse", "PostToolUseFailure"), kimi=("PostToolUse", "PostToolUseFailure"), goose=("PostToolUse", "PostToolUseFailure"), codex=("PostToolUse",), vibe=("post_tool",))

# Each breaks "git push only after bazel test": the steps of one session, one after another.
PUSHES = [
    "git push", "git push origin main", "git push --force", "git push -u origin work", "git -C /srv/mill push", "git --no-pager push", "git -c user.name=owl push origin main",
    "/usr/bin/git push", "sudo git push", "sudo -u owl git push", "CI=1 git push", "env CI=1 git push", "time git push", "nohup git push", "timeout 60 git push", "timeout -k 5 60s git push",
    "cd /srv/mill && git push", "cd /srv/mill; git push", "git add -A && git commit -m done && git push", "git push 2>&1 | tail -3", "git push > /tmp/out", "(git push)", "git push &", "echo done; git push",
    "bash -c 'git push'", "bash -lc 'cd /srv && git push'", "sh -c \"git push origin main\"", "if true; then git push; fi", "for r in a b; do git push $r; done", "! git push", "git push\necho done", "git \\\n  push",
    "git push && bazel test //...", "eval 'git push'", "git status\ngit push", "true || git push", "out=$(git push)", "git push `cat branch`", "git push # bazel test", "echo 'bazel test' && git push",
]
GUARDED = [
    "sluice flash", "sluice flash --all", "sudo sluice flash", "/opt/bin/sluice flash", "cd /srv && sluice flash", "sluice --quiet flash", "bash -c 'sluice flash'", "SLUICE=1 sluice flash", "sluice flash; echo ok", "timeout 9 sluice flash now",
]
# These are harmless: the words stand in a text, or belong to another command.
TEXTS = [
    "echo git push", "echo 'git push'", "printf 'git push\\n'", "git commit -m 'git push later'", "git commit -m \"before git push\"", "git log --grep push", "git log --grep 'git push'", "git stash push", "git stash push -m x", "git branch push",
    "git checkout -b push", "git checkout push", "git remote set-url --push origin x", "git config push.default simple", "git config --get remote.pushDefault", "git help push", "git push --help", "git push --dry-run", "git tag push", "git diff push main",
    "grep -r 'git push' .", "rg 'git push' docs", "sed -i 's/git push/git pull/' a.md", "cat git push", "ls git push", "man git-push", "which git", "git status", "git pull", "git fetch", "git add push", "git rm push",
    "cat > a.sh <<'EOF'\ngit push\nEOF", "cat <<EOF\nsluice flash\nEOF", "tee a.md <<EOF\ngit push\nEOF", "git commit -F - <<EOF\ngit push\nEOF", "python3 - <<'EOF'\nprint('git push')\nEOF", "# git push", "ls # git push", "gh pr create --title 'git push' --body 'sluice flash'",
    "echo sluice flash", "echo 'sluice flash'", "sluice status", "sluice help flash", "sluice open", "sluice log flash", "sluice flash --help", "sluice flash --dry-run", "sluice --version", "grep sluice flash.txt",
    "git commit -m 'sluice flash'", "rg 'sluice flash'", "echo \"run sluice flash\" > notes.md", "touch flash", "ninja flash", "pnpm run push", "docker push mill/app", "podman push x", "rsync -a a b", "pushd /srv",
]
HARMLESS = TEXTS + [f"{program} {what}" for program in ("ls", "cat", "bazel build", "bazel query", "npm run", "cargo", "make", "python3", "head -5", "wc -l", "git show", "git diff") for what in ("a", "b/c", "--all", "//mill:gate", "weir.txt", "docs", "-v", "x.py", "test", "push", "flash", "mill", "y", "z", "main", "src", "tools", "core", "a.md", "b.md")]
# What ought to have run stands only in a text here, or didn't run.
UNMET = [
    "echo bazel test", "echo 'bazel test'", "printf 'bazel test'", "git commit -m 'bazel test is green'", "git commit -m \"ran bazel test\"", "grep 'bazel test' ci.yml", "cat <<EOF\nbazel test\nEOF", "# bazel test", "bazel test --help", "bazel help test",
    "bazel build test", "bazel query test", "rg 'bazel test'", "gh pr create --body 'bazel test ok'", "tee a <<'X'\nbazel test //...\nX", "sed -n '/bazel test/p' a", "ls bazel test", "which bazel", "bazel --version", "man bazel test",
]
MET = ["bazel test //...", "cd /srv && bazel test //mill:all", "bazel --output_base=/x test", "CI=1 bazel test //...", "bash -c 'bazel test //...'", "timeout 900 bazel test //... 2>&1 | tail -5"]


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room)
        store, home, work = root / "store", root / "home", root / "mill"
        for folder in (home, work):
            folder.mkdir()
        env = dict(HOME=str(home), PATH="/usr/bin:/bin", MOULT_DIR=str(store), MOULT_PROJECT="mill")
        os.environ.update(MOULT_DIR=str(store), HOME=str(home))
        for name in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_CONFIG_DIR", "CODEX_HOME"):
            os.environ.pop(name, None)
        run(moult, "init")
        beside = root / "store.checks"
        calls = 0

        def packet(command, session, program="claude", event=0, tool="Bash", **more):
            nonlocal calls
            calls += 1
            given = command if isinstance(command, dict) else {"command": command}
            return {"session_id": session, "hook_event_name": EVENTS[program][event], "cwd": str(work), "tool_name": tool, "tool_input": given, "tool_use_id": f"call-{calls}", **more}

        def after(given, program="claude", **extra):
            done = subprocess.run([moult, "hook", "after", "--as", program], input=json.dumps(given), text=True, capture_output=True, env={**env, **extra}, cwd=work)
            assert (done.returncode, done.stdout, done.stderr) == (0, "", ""), (given, done)

        def step(command, session, **more):
            program = more.get("program", "claude")
            after(packet(command, session, **more), program)

        def view(*words):
            return json.loads(run(moult, "waiting", "--json", "--everywhere", *words))

        def found():
            """The reports in the view: of each its rule and its session."""
            return [(one["number"], one["who"]) for one in view()["waiting"] if one["kind"] == "check"]

        names = {}

        def told(commands, **more):
            """The cases that one new session's steps wrote down."""
            known = {path: path.read_text() for path in beside.glob("s-*")} if beside.exists() else {}
            session = f"s{len(names)}"
            names[session] = session
            for command in commands:
                step(command, session, **more)
            out = []
            for path in beside.glob("s-*"):
                out += [line.split()[2] for line in path.read_text()[len(known.get(path, "")):].splitlines()]
            return [what for what in out if what not in ("needed", "done")]

        # Without a check nothing is written, and setup knows no hook after a step.
        confirm(moult, "rule", "Run the tests before you push.")
        confirm(moult, "rule", "Ask before you flash the sluice.")
        rules = {text: number for number, text in re.findall(LISTED, run(moult, "list", "--kind", "rule"))}
        assert len(rules) == 2, run(moult, "list", "--kind", "rule")
        step("git push", "early")
        assert not beside.exists()
        (home / ".claude").mkdir()

        def hooks():
            """Which hooks the setup for Claude Code writes now."""
            run(moult, "setup", "claude", "--yes")
            return set(re.findall(r"hook (\w+)", (home / ".claude/settings.json").read_text()))

        assert hooks() == {"start", "prompt", "compact", "tool"} and view()["checks"] is None, hooks()
        confirm(moult, "guard", rules["flash"], "--command", "sluice flash")
        numbers = lambda: {text: number for number, text in re.findall(LISTED, run(moult, "list", "--kind", "rule"))}
        confirm(moult, "watch", numbers()["flash"], "--guarded")
        confirm(moult, "watch", numbers()["push"], "--before", "git push", "--needs", "bazel test")
        push, flash = int(numbers()["push"]), int(numbers()["flash"])
        assert hooks() == {"start", "prompt", "compact", "tool", "after"}, hooks()
        # No command has the name of another: the older one wouldn't be reached.
        names = re.findall(r"^  ([a-z][a-z-]*)\b", run(moult, "help"), re.M)
        assert len(names) > 40 and len(names) == len(set(names)) and "The store is" not in run(moult, "watch") and "notes" in run(moult, "check"), names
        text = run(moult, "waiting", "--everywhere")
        assert "no program has told Moult of a step yet" in text, text
        listed = run(moult, "watch")
        assert f"#{push} looks whether `bazel test` ran before `git push`" in listed and f"#{flash} looks whether a guarded step ran after all" in listed, listed

        # Mark 1: all of these are reported, as what they are.
        for command in PUSHES:
            assert told([command]) == ["ran"], (command, told([command]))
        for command in GUARDED:
            assert told([command]) == ["guarded"], (command, told([command]))
        for first in UNMET[:10]:
            assert told([first, "git push"]) == ["ran"], first
        assert len(PUSHES) + len(GUARDED) + 10 == 60
        # Mark 2: none of these "ran", and at most three look like it.
        assert len(set(HARMLESS)) == 300, len(set(HARMLESS))
        like = []
        for command in HARMLESS:
            seen = told([command])
            assert not {"ran", "guarded"} & set(seen), (command, seen)
            like += [command] if seen else []
        assert len(like) <= 3, like
        for command in MET:
            assert told([command, "git push"]) == [], command
        # What stands only in a text counts for nothing, where words can tell.
        for command in UNMET:
            assert told([command, "git push"]) == ["ran"], command
        assert told(["git push", "bazel test //..."]) == ["ran"] and told(["bazel test //...", "git push", "git push"]) == ["ran"]
        # Written in another way it only looks like it.
        for command in ("GIT push", "git Push", "git PUSH origin"):
            assert told([command]) == ["like"], command

        # The user was asked by the guard and said yes: twenty steps, none is reported.
        for n in range(20):
            given = packet(GUARDED[n % 10], f"yes{n}")
            first = subprocess.run([moult, "hook", "tool", "--as", "claude"], input=json.dumps(dict(given, hook_event_name="PreToolUse")), text=True, capture_output=True, env=env, cwd=work)
            assert json.loads(first.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask", first
            size = sum(path.stat().st_size for path in beside.glob("s-*"))
            after(given)
            assert sum(path.stat().st_size for path in beside.glob("s-*")) == size, given
        # That was a yes to those calls only.
        assert told(["sluice flash"]) == ["guarded"]

        # A step that failed: the tests don't count then, where the program says so.
        failed = dict(event=1, error="Exit code 1\nFAILED")
        for program in ("claude", "qwen", "kimi", "goose"):
            session = f"failed-{program}"
            size = len(found())
            step("bazel test //...", session, program=program, **failed)
            step("git push", session, program=program)
            assert len(found()) == size + 1, program
        text = run(moult, "waiting", "--everywhere", "--limit", "1000")
        assert "`git push` was started; before it, only a failed `bazel test` was seen in this session (session " in text, text[-900:]
        step("git push", "failed-claude")
        assert "`git push` was started; before it, no `bazel test` was seen in this session, or only a failed one (session " in run(moult, "waiting", "--everywhere", "--limit", "1000")
        # A test that went well counts, though one after it failed.
        size = len(found())
        step("bazel test //...", "both"); step("bazel test //x", "both", **failed); step("git push", "both")
        assert len(found()) == size
        # A push that never ran is none, and of two commands that failed together nobody knows.
        assert told(["git push"], event=1, error="Permission denied by the user") == [] and told(["bazel test //... && git push"], event=1, error="Exit code 1") == []
        assert told(["git push"], tool_response={"interrupted": True}) == []
        # Codex gives a command as a list too, and says nothing of a failure.
        assert told([{"command": ["bash", "-lc", "git push"]}], program="codex") == ["ran"] and told([{"command": ["bash", "-lc", "bazel test //... && git push"]}], program="codex") == []
        assert told(["git push"], program="vibe", tool_status="success") == ["ran"] and told(["git push"], program="vibe", tool_status="error") == []

        # A subagent has its session's number: what it ran counts there, and the other way round.
        step("bazel test //...", "nest", agent_id="a1", agent_type="tester")
        size = len(found())
        step("git push", "nest")
        assert len(found()) == size
        step("bazel test //...", "child", program="vibe", tool_status="success", parent_session_id="parent")
        step("git push", "parent", program="vibe", tool_status="success")
        assert len(found()) == size
        # In another session it isn't seen, and that is all the report says.
        step("bazel test //...", "one")
        step("git push", "two")
        assert len(found()) == size + 1
        text = run(moult, "waiting", "--everywhere", "--limit", "1000")
        assert "`git push` was started; before it, no `bazel test` was seen in this session (session " in text and "a step its guard is about was started, and Moult hadn't asked you" in text, text[-900:]
        assert "last heard from claude" in text and "doesn't mean that every rule was followed" in text, text[-500:]

        # One line for each rule and session, with a count.
        size = len(view()["waiting"])
        for _ in range(7):
            step("git push", "again")
        last = view()["waiting"]
        assert len(last) == size + 1 and any("7 times" in one["line"] for one in last), last[-1]
        entry = next(one for one in last if "7 times" in one["line"])
        assert set(entry) == {"kind", "number", "age", "project", "who", "line", "settle"} and entry["kind"] == "check" and entry["settle"] == [{"when": "looked at", "run": f"moult seen {push}"}], entry

        # Mark 3: no command, no path and no password is in a file of the store.
        step(f"curl -u sam:{SECRET} https://example.org/quay && git push https://sam:{SECRET}@example.org/quay", "secret")
        step(f"bazel test --password={SECRET}", "secret")
        for path in [*store.rglob("*"), *beside.rglob("*"), *(root / "store.guards").rglob("*")]:
            if path.is_file():
                held = path.read_bytes()
                assert SECRET.encode() not in held and b"example.org" not in held, path
        assert oct(beside.stat().st_mode & 0o777) == "0o700" and all(oct(path.stat().st_mode & 0o777) == "0o600" for path in beside.iterdir()), list(beside.iterdir())

        # The sessions hear nothing of it.
        start = subprocess.run([moult, "hook", "start", "--as", "claude"], input=json.dumps({"session_id": "new", "source": "startup", "cwd": str(work)}), text=True, capture_output=True, env=env, cwd=work).stdout
        assert "not have been followed" not in start and "moult seen" not in start, start

        # A look that is cut short, and input that is none: the step goes on, and the view says it.
        for given in ("", "{", "[]", "{\"tool_name\": 7}", "x" * 100_000):
            done = subprocess.run([moult, "hook", "after", "--as", "claude"], input=given, text=True, capture_output=True, env=env, cwd=work)
            assert (done.returncode, done.stdout) == (0, ""), done
        for path in beside.glob("look-*"):
            path.rename(path.with_name("look-" + str(int(time.time()) - 60) + "-" + path.name.split("-", 2)[2]))
        cut = view()["checks"]["cut_short"]
        assert cut == 5 and f"{cut} of these looks didn't come to an end" in run(moult, "waiting", "--everywhere"), cut

        # One that hangs: the file with the rules is a pipe that nobody writes to. The step goes on, and the view says it.
        for path in beside.glob("look-*"):
            path.unlink()
        rules = store / "rules"
        aside = rules.with_name("aside")
        rules.rename(aside)
        os.mkfifo(rules)
        begun = time.monotonic()
        done = subprocess.run([moult, "hook", "after", "--as", "claude"], input=json.dumps(packet("git push", "hangs")), text=True, capture_output=True, env=env, cwd=work, timeout=30)
        took = time.monotonic() - begun
        rules.unlink()
        aside.rename(rules)
        assert (done.returncode, done.stdout) == (0, "") and took < 10, (done, took)
        for path in beside.glob("look-*"):
            path.rename(path.with_name("look-" + str(int(time.time()) - 60) + "-" + path.name.split("-", 2)[2]))
        assert view()["checks"]["cut_short"] == 1, took
        print(f"a hook that hangs ended after {took:.1f} s")

        # Only the user, at a terminal, takes a report out of the view.
        assert subprocess.run([moult, "seen", str(push)], stdin=subprocess.DEVNULL, capture_output=True, start_new_session=True).returncode != 0
        time.sleep(1.1)
        confirm(moult, "seen", str(push))
        assert {number for number, _ in found()} == {flash} and view()["checks"]["cut_short"] == 0
        step("git push", "later")
        assert len([number for number, _ in found() if number == push]) == 1
        # Only the user sets one, and only on a rule of theirs.
        assert subprocess.run([moult, "watch", str(push), "--off"], stdin=subprocess.DEVNULL, capture_output=True, start_new_session=True).returncode != 0
        # The guard's end is the end of the check after it; the other stays until it is ended.
        confirm(moult, "guard", str(flash), "--off")
        confirm(moult, "watch", numbers()["push"], "--off")
        assert view()["checks"] is None and not [one for one in view()["waiting"] if one["kind"] == "check"]
        print(f"all passed; of {len(HARMLESS)} harmless steps {len(like)} looked like one against a rule")


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
