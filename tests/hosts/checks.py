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

LISTED = r"(?m)^#(\d+) rule[^\n]*\n(?:```\n)?[^\n]*?(push|flash|keys|settings|winch)"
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
            return [what for what in out if what not in ("needed", "done", "unclear")]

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
        # The same in every program that has such a hook.
        for name in ("codex", "qwen", "goose", "kimi", "vibe"):
            run(moult, "setup", name, "--yes")
        speaks = lambda: sorted(name for name in EVENTS if name != "claude" and any(f"hook after --as {name}" in path.read_text() for path in home.rglob("*") if path.is_file() and path.suffix in (".json", ".toml")))
        assert speaks() == ["codex", "goose", "kimi", "qwen", "vibe"], speaks()
        # Once more changes nothing, and undo leaves none of it.
        for name in ("codex", "qwen", "goose", "kimi", "vibe"):
            assert "All of it is there already" in run(moult, "setup", name, "--yes"), name
            run(moult, "setup", name, "--undo", "--yes")
        assert speaks() == [], speaks()
        for name in ("codex", "qwen", "goose", "kimi", "vibe"):
            run(moult, "setup", name, "--yes")
        # One of the user's own beside Moult's.
        settings = home / ".claude/settings.json"
        mixed = json.loads(settings.read_text())
        mixed["hooks"]["PostToolUse"].insert(0, {"matcher": "Edit", "hooks": [{"type": "command", "command": "crane tidy"}]})
        settings.write_text(json.dumps(mixed, indent=2))
        # No command has the name of another: the older one wouldn't be reached.
        taken = re.findall(r"^  ([a-z][a-z-]*)\b", run(moult, "help"), re.M)
        assert len(taken) > 40 and len(taken) == len(set(taken)) and "The store is" not in run(moult, "watch") and "notes" in run(moult, "check"), taken
        text = run(moult, "waiting", "--everywhere")
        assert "no program has told Moult of a step yet" in text, text
        listed = run(moult, "watch")
        assert f"#{push} looks whether `bazel test` ran before each `git push`" in listed and f"#{flash} looks whether a guarded step ran after all" in listed, listed

        # Mark 1: all of these are reported, as what they are.
        for command in PUSHES:
            assert told([command]) == ["ran"], (command, told([command]))
        for command in GUARDED:
            # Nothing says that `flash` isn't the value of `--quiet`.
            assert told([command]) == ["guarded-like" if "--quiet" in command else "guarded"], (command, told([command]))
        for first in UNMET[:10]:
            assert told([first, "git push"]) == ["ran"], first
        assert len(PUSHES) + len(GUARDED) + 10 == 60
        # The page has such a rule before the others.
        from page import page_of
        sheet = page_of(moult, "--everywhere")[1]
        rules = sheet.split('<h2 id="rules">')[1].split("</main>")[0]
        seen_rule = min(number for number, _ in found())
        assert re.search(r'<ul>\n<li><div class="top"><span class="kind check">May not have been followed</span><span>#%d</span>' % seen_rule, rules), rules[:900]
        assert f">moult seen {seen_rule}</code>" in rules and "was started; before it, no" in rules and "That nothing is reported doesn" in rules and re.search(r"and \d+ rules? to look at</h1>|but \d+ rules? (is|are) to look at</h1>", sheet), rules[:1500]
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
        assert told(["git push", "bazel test //..."]) == ["ran"] and told(["bazel test //...", "git push", "git push"]) == ["ran-again"]
        # Written in another way it only looks like it.
        for command in ("GIT push", "git Push", "git PUSH origin"):
            assert told([command]) == ["ran-like"], command
        # And uses up nothing: the tests before it are still there for the push after it.
        assert told(["bazel test //...", "GIT push", "git push"]) == []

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
        assert "`git push` was started; since the last one in this session, no `bazel test` was seen, or only a failed one (session " in run(moult, "waiting", "--everywhere", "--limit", "1000")
        # A push that failed uses up nothing: the tests went before the one that follows, too.
        size = len(found())
        step("bazel test //...", "upstream"); step("git push", "upstream", **failed); step("git push -u origin work", "upstream")
        assert len(found()) == size
        # Without the tests it was started all the same.
        assert told(["git push"], **failed) == ["ran-vain"]
        # Tests and push failed in one step: nobody knows which, so nothing is said of the next push.
        step("bazel test //... && git push", "together", **failed); step("git push", "together")
        assert len(found()) == size + 1
        step("git push", "together")
        assert len(found()) == size + 2
        assert told(["test -f x && sluice flash"], **failed) == [] and told(["sluice flash"], **failed) == ["guarded"]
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
        assert len(last) == size + 1 and any("7 times" in (one["seen"] or "") for one in last), last[-1]
        entry = next(one for one in last if "7 times" in (one["seen"] or ""))
        assert entry["kind"] == "check" and entry["note"] == "rule" and entry["line"] == "Run the tests before you push." and entry["settle"] == [{"when": "looked at", "run": f"moult seen {push}"}], entry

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

        # Of a very long file the newest lines count.
        known = set(beside.glob("s-*"))
        step("git status", "long"); step("bazel test //...", "long")
        long = (set(beside.glob("s-*")) - known).pop()
        long.write_text(f"{int(time.time())} 999999 done Bash long\n" * 40_000 + long.read_text())
        size = len(found())
        step("git push", "long")
        assert long.stat().st_size > 1 << 20 and len(found()) == size
        step("git push", "long")
        assert len(found()) == size + 1

        # Two hooks at the same moment: each writes its line, and each yes is remembered.
        guards = [dict(packet("sluice flash", f"both{n}"), hook_event_name="PreToolUse") for n in range(24)]
        asked = [subprocess.Popen([moult, "hook", "tool", "--as", "claude"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=env, cwd=work, text=True) for _ in guards]
        for one, given in zip(asked, guards):
            one.stdin.write(json.dumps(given)); one.stdin.close()
        assert [one.wait(30) for one in asked] == [0] * 24
        # While the log of the guards changes its file, a line may be in both, and counts once.
        guards_log = Path(str(beside)[:-len(".checks")] + ".guards")
        asked_times = lambda: re.findall(r"asked (\d+)", run(moult, "guard"))
        before = asked_times()
        (guards_log / "log.before").write_bytes((guards_log / "log").read_bytes())
        assert before and int(before[0]) >= 24 and asked_times() == before, (before, asked_times())
        (guards_log / "log.before").unlink()
        size = len(found())
        at_once = [dict(given, hook_event_name="PostToolUse") for given in guards] + [packet("git push", "crowd") for _ in range(24)]
        ended = [subprocess.Popen([moult, "hook", "after", "--as", "claude"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=env, cwd=work, text=True) for _ in at_once]
        for one, given in zip(ended, at_once):
            one.stdin.write(json.dumps(given)); one.stdin.close()
        assert [one.wait(30) for one in ended] == [0] * 48
        last = view()["waiting"]
        assert len(found()) == size + 1 and any("24 times" in (one["seen"] or "") for one in last), [one["seen"] for one in last][-4:]

        # Only the user, at a terminal, takes a report out of the view.
        assert subprocess.run([moult, "seen", str(push)], stdin=subprocess.DEVNULL, capture_output=True, start_new_session=True).returncode != 0
        time.sleep(1.1)
        confirm(moult, "seen", str(push))
        assert {number for number, _ in found()} == {flash} and view()["checks"]["cut_short"] == 0
        step("git push", "later")
        assert len([number for number, _ in found() if number == push]) == 1
        # Only the user sets one, and only on a rule of theirs.
        assert subprocess.run([moult, "watch", str(push), "--off"], stdin=subprocess.DEVNULL, capture_output=True, start_new_session=True).returncode != 0
        # Sessions long over go after 60 days, but not with something that the user hasn't seen.
        old = str(int(time.time()) - 61 * 24 * 3600)
        for name, lines in (("s-empty", f"{old} {push} done Bash a\n"), ("s-seen", f"{old} {push} ran Bash b\n"), ("s-open", f"{old} 999999 ran Bash c\n")):
            (beside / name).write_text(lines)
        (beside / "s-young").write_text(f"{int(time.time()) - 59 * 24 * 3600} {push} done Bash d\n")
        # Another hook has just made its file, and its line isn't in it yet.
        for name in ("s-begun", "s-bare"):
            (beside / name).write_text("")
        os.utime(beside / "s-bare", (int(old), int(old)))
        step("git push", "a new one")
        assert (beside / "s-begun").exists() and not (beside / "s-bare").exists()
        assert {path.name for path in beside.glob("s-*")} >= {"s-open", "s-young"} and not (beside / "s-empty").exists() and not (beside / "s-seen").exists()

        # A rule gets a new number with its guard: what was seen stays, and so does what is known.
        time.sleep(1.1)
        confirm(moult, "seen")
        step("git push", "moved")
        step("bazel test //...", "moved on")
        confirm(moult, "guard", str(push), "--command", "git push --force")
        newer = int(numbers()["push"])
        assert newer != push and [number for number, _ in found()] == [newer], (push, newer, found())
        step("git push", "moved on")
        assert len(found()) == 1, view()["waiting"]
        # A guarded step and an untested push are two reports, each with its own count.
        confirm(moult, "watch", str(newer), "--guarded")
        push = int(numbers()["push"])
        assert f"#{push} looks whether a guarded step ran after all; whether `bazel test` ran before each `git push`" in run(moult, "watch"), run(moult, "watch")
        step("git push", "mixed"); step("git push", "mixed"); step("git push --force", "mixed")
        mixed = [one["seen"] for one in view()["waiting"] if one["number"] == push and "moved" not in one["who"]]
        assert len(mixed) == 3 and sum("3 times" in one for one in mixed) == 1 and sum("guard is about" in one for one in mixed) == 1, mixed
        time.sleep(1.1)
        confirm(moult, "seen", str(push))
        assert found() == []

        # A guarded path: what is removed beside it isn't it, and what was removed is.
        confirm(moult, "rule", "Ask before you touch the keys.")
        confirm(moult, "guard", numbers()["keys"], "--path", str(work / "keys"))
        confirm(moult, "watch", numbers()["keys"], "--guarded")
        for command in HARMLESS + [f"cd {work} && rm -f build.log", f"cd {work} && mv a b", f"cd {work} && chmod 755 run.sh", "git checkout -b keys"]:
            seen = told([command])
            assert not seen or command in like, (command, seen)
        for command in ("rm -rf keys", f"cd {root} && rm -rf mill/keys", "mv keys old", "git rm -r keys"):
            assert not (work / "keys").exists() and told([command]) == ["guarded"], command
        assert told([f"rm -rf {work}"]) == ["guarded-like"] and told([f"cd {root} && rm -rf mill"]) == ["guarded-like"]
        confirm(moult, "rule", "Leave the settings alone.")
        confirm(moult, "guard", numbers()["settings"], "--path", ".env")
        confirm(moult, "watch", numbers()["settings"], "--guarded")
        assert told(["rm .env"]) == ["guarded"] and told(["rm .envelope"]) == []

        # A check of one project stays out of another.
        confirm(moult, "rule", "Oil the winch before you lift.", "--scope", "project:weir")
        confirm(moult, "watch", numbers()["winch"], "--before", "winch lift", "--needs", "winch oil")
        assert told(["winch lift"]) == []
        after(packet("winch lift", "weir"), MOULT_PROJECT="weir")
        assert [one["project"] for one in view()["waiting"] if one["number"] == int(numbers()["winch"])] == ["weir"]

        # A folder that was open to others is closed, and until then `doctor` says so.
        beside.chmod(0o755)
        assert "WHAT CHECKS SAW" in run(moult, "doctor")
        step("git status", "open")
        assert oct(beside.stat().st_mode & 0o777) == "0o700" and "WHAT CHECKS SAW" not in run(moult, "doctor")

        # The guard's end is the end of the check after it; the others stay until they are ended.
        open_still = len(found())
        confirm(moult, "guard", str(flash), "--off")
        for what in ("push", "keys", "settings", "winch"):
            ended = confirm(moult, "watch", numbers()[what], "--off")
            assert ("That was the last check" in ended) == (what == "winch"), ended
        # What was seen stays until the user has looked, and the hook goes with the next setup.
        assert view()["checks"] is None and len(found()) == open_still > 0
        assert hooks() == {"start", "prompt", "compact", "tool"}, hooks()
        assert [one["hooks"][0]["command"] for one in json.loads(settings.read_text())["hooks"]["PostToolUse"]] == ["crane tidy"], settings.read_text()
        before = settings.read_bytes()
        assert "All of it is there already" in run(moult, "setup", "claude", "--yes") and settings.read_bytes() == before
        for name in ("codex", "qwen", "goose", "kimi", "vibe"):
            run(moult, "setup", name, "--yes")
        assert speaks() == [], speaks()
        print(f"all passed; of {len(HARMLESS)} harmless steps {len(like)} looked like one against a rule")


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
