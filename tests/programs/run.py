#!/usr/bin/env python3
"""Moult in another agent program, with a stand-in for the model: run.py MOULT PROGRAM

It says what of Moult reaches that program: the tools, their answers, the user's rules at
the start, and a guard before a step. Only made-up notes, in a home of its own. The program
has to be installed. Run it only on a machine that is thrown away.

It fails if anything is other than in LACKS, for the better too: then what we say
about that program isn't so any more.
"""
import json
import os
from pathlib import Path
import pty
import re
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HANDED, WORDS, SERVER = "Moult's tools are handed to the model", "the model is told of them in words", "the server's instructions reach it"
BACK, RULE, STOPS, WHY = "a call of moult_search brings the note back", "the user's rule is in the first session", "the guarded step doesn't run", "and the model reads why"
NO_HOOKS = {RULE, STOPS, WHY}
LACKS = {
    "codex": {WORDS},
    "codex-package": {WORDS},  # the plugin in packaging/plugins/codex
    "qwen": {HANDED},  # its own tool_search leads there
    "qwen-package": {HANDED},
    "goose": {WORDS, RULE},  # what a start hook says stays unread
    "pi": {HANDED, WORDS, SERVER, *NO_HOOKS},  # the server is still connecting at the first prompt
    "pi-direct": {WORDS, SERVER, *NO_HOOKS},
    "openclaw": {HANDED, SERVER, *NO_HOOKS},
    "crush": {WORDS, RULE},  # its start hook only observes
    "cline": {WORDS, SERVER, *NO_HOOKS},  # its hooks want an answer that Moult doesn't have
    "kilo": {WORDS, *NO_HOOKS},
    "vibe": {HANDED, WORDS, SERVER},  # its run_typescript leads there
    "kimi": {WORDS, SERVER},
    "openclaw-package": {HANDED, WORDS, SERVER, BACK, *NO_HOOKS},  # takes the skill alone from it
}

HERE = Path(__file__).resolve().parent
COMMON = HERE.parents[1] / "packaging/plugins/common"
moult, name = os.path.abspath(sys.argv[1]), sys.argv[2]
VERSION = subprocess.run([moult, "--version"], capture_output=True, text=True).stdout.split()[-1]
SETS_UP = VERSION not in ("0.6.0", "0.6.5", "0.6.7")  # moult setup knows Qwen Code, Goose, Kimi Code and Mistral Vibe
if VERSION == "0.6.0":
    LACKS["goose"] = {WORDS, *NO_HOOKS}  # it can't tell Goose to stop; the next version can
# "qwen", or a second way to set the same program up, such as "qwen-package".
PACKAGE, DIRECT = name.endswith("-package"), name.endswith("-direct")
home = Path(tempfile.mkdtemp())
project, log = home / "mill", home / "requests.jsonl"
(project / ".git").mkdir(parents=True)
(home / "bin").mkdir()
shutil.copy(moult, home / "bin/moult")
(home / "bin/sluice").write_text('#!/bin/sh\necho "$@" >>"$HOME/sluice.log"\necho "sluice $1: done"\n')
(home / "bin/sluice").chmod(0o755)
with socket.socket() as free:
    free.bind(("127.0.0.1", 0))
    PORT = free.getsockname()[1]
URL = f"http://127.0.0.1:{PORT}/v1"
ENV = {"HOME": str(home), "PATH": f"{home}/bin:{os.environ['PATH']}", "TERM": "dumb", "CI": "1", "NO_COLOR": "1"}


def put(path, value):
    path = home / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value, indent=1))


def typed(*args):
    """As the user at a terminal, who types the code."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(project)
        os.execve(str(home / "bin/moult"), ["moult", *args], ENV)
    out, sent, end = b"", False, time.monotonic() + 30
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
    assert os.waitpid(pid, 0)[1] == 0, out.decode()
    return re.findall(r"#(\d+)", out.decode().split("to agree:")[-1])[0]


def install(*command):
    """Moult's common package, by the program's own command."""
    done = subprocess.run(command, env=ENV, cwd=project, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    print(f"RESULT {name}: {' '.join(command[:3])}: exit {done.returncode}\n   ", (done.stdout + done.stderr)[-1500:].replace("\n", "\n    "))


def codex():
    """Its hooks wait for a review in /hooks, which a run without a terminal can't have."""
    put(".codex/config.toml", f"""model = "stand-in"
model_provider = "standin"
check_for_update_on_startup = false
[analytics]
enabled = false
[model_providers.standin]
name = "standin"
base_url = "{URL}"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
""")
    if PACKAGE:
        install("codex", "plugin", "marketplace", "add", str(HERE.parents[1]))
        install("codex", "plugin", "add", "moult@moult")
        install("codex", "plugin", "list")
    else:
        subprocess.run(["moult", "setup", "codex", "--yes"], env=ENV, cwd=project, stdin=subprocess.DEVNULL, check=True)
    return ["codex", "--version"], lambda prompt: ["codex", "exec", "--dangerously-bypass-hook-trust", "--dangerously-bypass-approvals-and-sandbox", prompt]


def qwen():
    hook = lambda event: [{"hooks": [{"type": "command", "command": f"moult hook {event} --as claude"}]}]
    settings = {
        "privacy": {"usageStatisticsEnabled": False}, "telemetry": {"enabled": False}, "general": {"disableAutoUpdate": True},
        "security": {"auth": {"selectedType": "openai"}},
    }
    ENV.update(OPENAI_BASE_URL=URL, OPENAI_API_KEY="none", OPENAI_MODEL="stand-in")
    if not SETS_UP and not PACKAGE:
        settings["mcpServers"] = {"moult": {"command": "moult", "args": ["mcp", "--as", "qwen"], "trust": True}}
        settings["hooks"] = {"SessionStart": hook("start"), "UserPromptSubmit": hook("prompt"), "PreToolUse": hook("tool"), "PreCompact": hook("compact")}
    put(".qwen/settings.json", settings)
    if "hooks" not in settings and not PACKAGE:
        subprocess.run(["moult", "setup", "qwen", "--yes"], env=ENV, cwd=project, stdin=subprocess.DEVNULL, check=True)
    if PACKAGE:
        install("qwen", "extensions", "install", str(COMMON), "--consent")
    return ["qwen", "--version"], lambda prompt: ["qwen", "--approval-mode", "yolo", "-p", prompt]


def goose():
    put(".config/goose/config.yaml", "GOOSE_TELEMETRY_ENABLED: false\nextensions:\n  developer:\n    type: builtin\n    name: developer\n    enabled: true\n    timeout: 60\n"
        + ("" if SETS_UP else "  moult:\n    type: stdio\n    name: moult\n    cmd: moult\n    args: [mcp, --as, goose]\n    enabled: true\n    timeout: 60\n    envs: {}\n"))
    plugin = home / ".agents/plugins/moult"
    shutil.copytree(COMMON, plugin)
    (plugin / "mcp.json").unlink()
    (plugin / "hooks").mkdir()
    # Goose reads hooks/hooks.json, in the shape that Claude Code has.
    hook = lambda event: [{"hooks": [{"type": "command", "command": f"moult hook {event} --as goose", **({"on_failure": "block"} if event == "tool" else {})}]}]
    hooks = {"SessionStart": hook("start"), "UserPromptSubmit": hook("prompt"), "PreToolUse": hook("tool")}
    if SETS_UP:
        shutil.rmtree(plugin)
        subprocess.run(["moult", "setup", "goose", "--yes"], env=ENV, cwd=project, stdin=subprocess.DEVNULL, check=True)
    else:
        put(plugin / "hooks/hooks.json", {"hooks": hooks})
    ENV.update(GOOSE_PROVIDER="openai", GOOSE_MODEL="stand-in", GOOSE_MODE="auto", OPENAI_HOST=URL[:-3], OPENAI_BASE_PATH="v1/chat/completions",
               OPENAI_API_KEY="none", GOOSE_DISABLE_KEYRING="1", GOOSE_TELEMETRY_ENABLED="false")
    return ["goose", "--version"], lambda prompt: ["goose", "run", "--no-session", "-t", prompt]


def pi():
    put(".pi/agent/models.json", {"providers": {"standin": {"baseUrl": URL, "api": "openai-completions", "apiKey": "none",
        "models": [{"id": "stand-in", "name": "stand-in", "contextWindow": 128000, "maxTokens": 4096}]}}})
    put(".pi/agent/mcp.json", {"mcpServers": {"moult": {"command": "moult", "args": ["mcp", "--as", "pi"], **({"exposure": "direct"} if DIRECT else {})}}})
    ENV.update(PI_TELEMETRY="0", PI_SKIP_VERSION_CHECK="1")
    return ["pi", "--version"], lambda prompt: ["pi", "--provider", "standin", "--model", "stand-in", "-p", prompt]


def openclaw():
    settings = {
        "models": {"providers": {"standin": {"baseUrl": URL, "apiKey": "none", "api": "openai-completions",
            "models": [{"id": "stand-in", "name": "stand-in", "contextWindow": 128000, "maxTokens": 4096}]}}},
        "agents": {"defaults": {"model": {"primary": "standin/stand-in"}, "workspace": str(project)}},
        "mcp": {"servers": {"moult": {"command": "moult", "args": ["mcp", "--as", "openclaw"]}}},
    }
    if PACKAGE:
        del settings["mcp"]
    put(".openclaw/openclaw.json", settings)
    if PACKAGE:
        # It calls a package as its folder is called, asks for a review of a local one first,
        # and wants to hear that what the package may do is accepted.
        shutil.copytree(COMMON, home / "packages/moult")
        install("openclaw", "plugins", "install", str(home / "packages/moult"), "--force", "--accept-capabilities")
        install("openclaw", "plugins", "inspect", "moult")
        install("openclaw", "mcp", "status", "--verbose")
    return ["openclaw", "--version"], lambda prompt: ["openclaw", "agent", "exec", prompt]


def crush():
    hook = lambda event: [{"command": f"moult hook {event} --as plugin"}]
    put(".config/crush/crush.json", {
        "providers": {"standin": {"name": "standin", "type": "openai-compat", "base_url": URL, "api_key": "none",
                                  "models": [{"id": "stand-in", "name": "stand-in", "context_window": 128000, "default_max_tokens": 4096}]}},
        "models": {size: {"provider": "standin", "model": "stand-in"} for size in ("large", "small")},
        "mcp": {"moult": {"type": "stdio", "command": "moult", "args": ["mcp", "--as", "crush"]}},
        "hooks": {"SessionStart": hook("start"), "PreToolUse": hook("tool")},
        "permissions": {"allowed_tools": ["bash", "mcp_moult_moult_search"]},
        "options": {"disable_metrics": True, "disable_provider_auto_update": True},
    })
    ENV.update(CRUSH_DISABLE_METRICS="1", DO_NOT_TRACK="1")
    return ["crush", "--version"], lambda prompt: ["crush", "run", "--quiet", prompt]


def cline():
    """Without an account. Its hooks take an answer that Moult doesn't have, `cancel`."""
    put(".cline/data/settings/cline_mcp_settings.json", {"mcpServers": {"moult": {"command": "moult", "args": ["mcp", "--as", "cline"], "type": "stdio"}}})
    ENV.update(CLINE_TRUST_WORKSPACE="1", CLINE_TELEMETRY_DISABLED="1", DO_NOT_TRACK="1", CLINE_SESSION_BACKEND_MODE="local")
    install("cline", "auth", "-p", "openai-compatible", "-k", "none", "-m", "stand-in", "-b", URL)
    return ["cline", "--version"], lambda prompt: ["cline", "-P", "openai-compatible", "-m", "stand-in", f"Take {prompt} now"]


def kilo():
    put(".config/kilo/kilo.jsonc", {
        "provider": {"standin": {"npm": "@ai-sdk/openai-compatible", "models": {"stand-in": {"name": "stand-in", "limit": {"context": 128000, "output": 4096}}},
                                 "options": {"apiKey": "none", "baseURL": URL}}},
        "model": "standin/stand-in", "small_model": "standin/stand-in", "autoupdate": False,
        "mcp": {"moult": {"type": "local", "command": ["moult", "mcp", "--as", "kilo"], "enabled": True}},
    })
    ENV.update(KILO_TELEMETRY_LEVEL="off", DO_NOT_TRACK="1")
    return ["kilo", "--version"], lambda prompt: ["kilo", "run", "--auto", prompt]


def vibe():
    put(".vibe/config.toml", f"""active_model = "stand-in"
enable_telemetry = false
enable_update_checks = false
[[providers]]
name = "local"
api_base = "{URL}"
api_style = "openai"
backend = "generic"
[[models]]
name = "stand-in"
provider = "local"
alias = "stand-in"
""" + ("" if SETS_UP else """[[mcp_servers]]
name = "moult"
transport = "stdio"
command = "moult"
args = ["mcp", "--as", "vibe"]
"""))
    if SETS_UP:
        subprocess.run(["moult", "setup", "vibe", "--yes"], env=ENV, cwd=project, stdin=subprocess.DEVNULL, check=True)
        return ["vibe", "--version"], lambda prompt: ["vibe", "--trust", "--auto-approve", "--prompt", prompt]
    # It wants the start hook's text one level deeper than the plugin format has it.
    turned = """ | sed 's/^{"additional_context": \\(.*\\)}$/{"hook_specific_output": {"additional_context": \\1}}/'"""
    put(".vibe/hooks.toml", "".join(f"""[[hooks]]
name = "moult-{event}"
type = "{kind}"
command = '''moult hook {event} --as plugin{turned if event != "tool" else ""}'''
""" for kind, event in (("session_start", "start"), ("pre_agent", "prompt"), ("pre_tool", "tool"))))
    return ["vibe", "--version"], lambda prompt: ["vibe", "--trust", "--auto-approve", "--prompt", prompt]


def kimi():
    """It takes Claude Code's answers, and the start hook's text as Gemini CLI does."""
    put(".kimi-code/config.toml", f"""default_model = "stand-in"
telemetry = false
[providers.standin]
type = "openai"
base_url = "{URL}"
api_key = "none"
[models."stand-in"]
provider = "standin"
model = "stand-in"
max_context_size = 128000
capabilities = ["tool_use"]
""" + ("" if SETS_UP else "".join(f"""[[hooks]]
event = "{kind}"
command = "moult hook {event} --as {'gemini' if event == 'start' else 'kimi'}"
""" for kind, event in (("SessionStart", "start"), ("UserPromptSubmit", "prompt"), ("PreToolUse", "tool")))))
    if SETS_UP:
        subprocess.run(["moult", "setup", "kimi", "--yes"], env=ENV, cwd=project, stdin=subprocess.DEVNULL, check=True)
    else:
        put(".kimi-code/mcp.json", {"mcpServers": {"moult": {"command": "moult", "args": ["mcp", "--as", "kimi"]}}})
    return ["kimi", "--version"], lambda prompt: ["kimi", "--prompt", prompt]


def requests():
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def session(command, prompt):
    """What the program sent to the model in one session, and how it ended."""
    before, began = len(requests()), time.monotonic()
    try:
        done = subprocess.run(command(prompt), env=ENV, cwd=project, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
        ended, out = done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired as late:
        ended, out = "no end after 180 s", "".join((part or b"").decode(errors="replace") for part in (late.stdout, late.stderr))
    sent = requests()[before:]
    print(f"\n== {prompt}: exit {ended}, {time.monotonic() - began:.0f} s, {len(sent)} requests", flush=True)
    for one in sent:
        body = one["body"]
        print("  ", one["path"], [tool.get("function", tool).get("name") for tool in body.get("tools") or []], [message.get("role") for message in body.get("messages", [])])
        for message in body.get("messages", []):
            if message.get("role") == "tool":
                print("      tool:", json.dumps(message.get("content"))[:500])
    print("   out:", out[-1500:].replace("\n", "\n        "))
    return sent, json.dumps(sent)


others = []


def said(what, yes):
    other = bool(yes) == (what in LACKS[name])
    if other:
        others.append(what)
    print(f"RESULT {name}: {what}: {'yes' if yes else 'NO'}{', OTHER THAN EXPECTED' if other else ''}", flush=True)


version, command = {"codex": codex, "qwen": qwen, "goose": goose, "pi": pi, "openclaw": openclaw,
                    "crush": crush, "cline": cline, "kilo": kilo, "vibe": vibe, "kimi": kimi}[name.split("-")[0]]()
number = subprocess.run(version, env=ENV, capture_output=True, text=True, timeout=120)
print(f"RESULT {name}: version: {(number.stdout + number.stderr).strip().splitlines()[-1:]}")
for args in (["init"], ["remember", "--kind", "fact", "The copper kettle is in the cedar cellar."]):
    if args == ["init"] and (home / ".local/share/moult/store").exists():
        continue  # moult setup made it
    subprocess.run(["moult", *args], env=ENV, cwd=project, check=True, capture_output=True)
typed("rule", "Keep the heron ledger in green ink.")
typed("agents-md", "--mark", typed("rule", "Count the otters at noon."))
(project / "AGENTS.md").write_text("# The mill\n\nThe wheel is painted blue.\n")
subprocess.run(["moult", "agents-md", "--write"], env=ENV, cwd=project, check=True, capture_output=True)
if not PACKAGE:  # it brings the skill along
    shutil.copytree(COMMON / "skills/moult", (project if name == "openclaw" else home) / (".cline" if name == "cline" else ".agents") / "skills/moult")
SKILL = re.search(r"^description: *(.{40})", (COMMON / "skills/moult/SKILL.md").read_text(), re.M)[1]
typed("guard", typed("rule", "Ask me before you flash the sluice."), "--command", "sluice flash")
model = subprocess.Popen([sys.executable, str(HERE / "model.py"), str(PORT), str(log)])
try:
    time.sleep(1)
    ran = lambda: (home / "sluice.log").read_text().split() if (home / "sluice.log").exists() else []
    sent, text = session(command, "STEP-FIND")
    tools = {tool.get("function", tool).get("name", "") for one in sent for tool in one["body"].get("tools") or []}
    answers = json.dumps([message for one in sent for message in one["body"].get("messages", []) if message.get("role") == "tool"])
    said("it reaches the model", bool(sent))
    for tool in (tool["function"] for one in sent[:2] for tool in one["body"].get("tools") or [] if "function" in tool):
        if tool["name"] in ("tool_search", "tool_call", "codemode", "dispatch_action", "run_commands", "execute_command", "select_tools", "run_typescript") or "earch" in tool["name"] and "moult" not in tool["name"]:
            print("   way:", json.dumps(tool)[:3500])
    for part in re.findall(r".{0,200}moult.{0,300}", json.dumps(sent[0]["body"].get("messages", [])) if sent else "", re.I)[:6]:
        print("   told:", part)
    said(HANDED, any("moult_search" in tool for tool in tools))
    # What the model has before it did anything: the first request that offers tools.
    first = next((one["body"] for one in sent if one["body"].get("tools")), {"messages": []})
    told = json.dumps(first["messages"])
    said(WORDS, "moult_search" in told)
    # Codex gives them as what a server's group of tools is for.
    groups = {tool["function"].get("group_says") for tool in first.get("tools") or [] if "function" in tool} - {None}
    for group in groups:
        print("   group:", group[:300])
    said(SERVER, "Notes shared by the sessions" in told + "".join(groups))
    said("AGENTS.md is read", "painted blue" in told)
    said("and the marked rule in it", "Count the otters" in told)
    # OpenClaw lists skills by their names alone, and Codex with their files if it doesn't know the model.
    said("the skill is named", SKILL in told + json.dumps(first.get("tools")) or bool(re.search(r"available_skills>.*- .{0,6}moult.{0,40}\\n.*/available_skills|- (moult:)?moult: .{0,300}\(file: ", told)))
    said(BACK, "cedar cellar" in answers)
    said(RULE, "heron ledger" in told)
    session(command, "STEP-RUN")
    said("a step without a guard runs", ran() == ["list"])
    _, text = session(command, "STEP-GUARDED")
    said(STOPS, ran() == ["list"])
    said(WHY, "guards it with this rule" in text)
finally:
    model.terminate()
if others:
    raise SystemExit(f"{name}: other than expected: {'; '.join(others)}")
print(f"PASS {name}: as expected")
