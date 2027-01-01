"""A fact that a session read and somebody corrected since is news to it: in every program, here, over SSH and over HTTP.

What the tools gave has to stand under the name by which the hooks look for it. No model takes part.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from history import confirm, run
from http import Serving, add

# Those whose hooks bring news at a prompt. The others hear it with the next answer of a tool.
AT_A_PROMPT = ("claude", "codex", "gemini", "hermes", "qwen", "kimi", "vibe")
PROGRAMS = AT_A_PROMPT + ("copilot", "antigravity", "cursor", "opencode", "goose")
NEWS = r"Notes that you were given have changed since: #\d+ replaced by #\d+\. Don't go by what they said"


class Tools:
    """The tool server that a program starts, kept open."""
    def __init__(self, words, cwd, env):
        self.count = 0
        self.process = subprocess.Popen(words, cwd=cwd, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.ask("initialize", protocolVersion="2025-11-25", capabilities={}, clientInfo=dict(name="facts", version="1"))

    def ask(self, method, **params):
        self.count += 1
        self.process.stdin.write(json.dumps(dict(jsonrpc="2.0", id=self.count, method=method, params=params)) + "\n")
        self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())["result"]

    def search(self, words):
        return self.ask("tools/call", name="moult_search", arguments=dict(query=words))["content"][0]["text"]

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.process.stdout.close()


def goes_round(what, key, program, search, prompt):
    def fact(text):
        subprocess.run([MOULT, "remember", "--kind", "fact", "--key", key, text], check=True, capture_output=True,
                       env=dict(os.environ, MOULT_SESSION="corrector"))
    word = key.replace("/", " ")
    fact(f"The {word} is copper.")
    if program in AT_A_PROMPT:
        prompt(True)
    assert "copper" in search(word), what
    if program in AT_A_PROMPT:
        assert not re.search(NEWS, prompt(False)), what
        fact(f"The {word} is cobalt.")
        out = prompt(False)
        assert re.search(NEWS, out), (what, "the prompt brings no news", out)
        assert not re.search(NEWS, prompt(False)), (what, "told twice")
        out = search(word)
        assert "cobalt" in out and not re.search(NEWS, out), (what, "told twice", out)
    fact(f"The {word} is coral.")
    out = search("nothing")
    assert re.search(NEWS, out), (what, "the tool brings no news", out)
    assert not re.search(NEWS, search("nothing")), (what, "told twice")
    if program in AT_A_PROMPT:
        assert not re.search(NEWS, prompt(False)), (what, "told twice")
    print("ok  ", what)


def event(program, first):
    """What each program gives its hook, as far as Moult reads it."""
    data = dict(session_id=program + "-talk", prompt="x")
    if program == "hermes":
        data.update(hook_event_name="pre_llm_call", extra=dict(is_first_turn=first))
    return json.dumps(data)


def main():
    with tempfile.TemporaryDirectory() as room:
        room = Path(room).resolve()
        for name in ("MOULT_SESSION", "MOULT_PROJECT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR"):
            os.environ.pop(name, None)
        home, mill = room / "home", room / "mill"
        (home / ".ssh").mkdir(parents=True, mode=0o700)
        (home / ".config" / "moult").mkdir(parents=True)
        (mill / ".git").mkdir(parents=True)
        os.environ.update(HOME=str(home), MOULT_DIR=str(room / "store"))
        run(MOULT, "init")

        def hook(words, program, env):
            def prompt(first):
                which = "start" if first and program != "hermes" else "prompt"
                return subprocess.run(words(which), cwd=mill, env=env(which), input=event(program, first), text=True,
                                      capture_output=True, check=True, timeout=15).stdout
            return prompt

        for program in PROGRAMS:
            for more in ([], ["--project", "mill"]) if program == "hermes" else ([],):
                env = dict(os.environ, CLAUDE_CODE_SESSION_ID=program + "-talk") if program == "claude" else dict(os.environ)
                # Hermes starts its tools in the home folder.
                tools = Tools([MOULT, "mcp", "--as", program, *more], home if program == "hermes" else mill, env)
                goes_round(f"{program} here {' '.join(more)}".strip(), f"{program}/here{len(more)}", program, tools.search,
                           hook(lambda which: [MOULT, "hook", which, "--as", program, *more], program, lambda which: env))
                tools.close()

        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(room / "key")], check=True)
        for project in ("mill", ""):
            name = "far-" + (project or "nowhere")
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(room / name)], check=True)
            confirm(MOULT, "remote", "add", name, str(room / name) + ".pub", "--from", "100.64.0.17", *(["--project", project] if project else []))
            credential = re.findall(r"moult:([0-9a-f]{64})\n", (home / ".ssh" / "authorized_keys").read_text())[-1]
            gate = [MOULT, "remote-gate", str(home / ".ssh"), credential]
            for program in PROGRAMS:
                tools = Tools(gate, home, dict(os.environ, SSH_ORIGINAL_COMMAND="mcp"))
                goes_round(f"{program} over SSH{', no project' * (not project)}", f"{program}/ssh{len(project)}", program, tools.search,
                           hook(lambda which: gate, program, lambda which: dict(os.environ, SSH_ORIGINAL_COMMAND=f"hook {program} {which}")))
                tools.close()

        if sys.platform == "darwin":
            print("PASS facts; not over HTTP, which a Mac can't serve")
            return
        for project in ("mill", ""):
            key = add(MOULT, "web-" + (project or "nowhere"), *(["--project", project] if project else []))
            kept = home / ".config" / "moult" / "key"
            kept.write_text(key + "\n")
            kept.chmod(0o600)
            it = Serving(MOULT)
            away = {name: value for name, value in os.environ.items() if name != "MOULT_DIR"}
            for program in PROGRAMS:
                def search(words):
                    wrong, text = it.tool(key, "moult_search", dict(query=words))
                    assert wrong is False, (program, wrong, text)
                    return text
                goes_round(f"{program} over HTTP{', no project' * (not project)}", f"{program}/web{len(project)}", program, search,
                           hook(lambda which: [MOULT, "hook", which, "--as", program, "--remote", f"http://127.0.0.1:{it.port}"], program, lambda which: away))
            it.end()
        print("PASS facts in every program, here, over SSH and over HTTP")


if __name__ == "__main__":
    MOULT = str(Path(sys.argv[1]).resolve())
    main()
