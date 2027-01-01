#!/bin/bash
# Sets every program up in a home folder of its own, runs what was written there
# the way the program would, and takes it out again.
#
#   tests/setup/run.sh ./moult
#
# It needs bash and python3, to read the settings as somebody else would.
set -u
moult=$(realpath "${1:?which program?}"); dir=$(mktemp -d) || exit 2
trap 'rm -rf "$dir"' EXIT
export HOME=$dir/home; mkdir -p "$HOME/mill/.git" "$HOME/mill/deep"
unset MOULT_DIR MOULT_SESSION MOULT_PROJECT XDG_DATA_HOME XDG_CONFIG_HOME CODEX_HOME COPILOT_HOME HERMES_HOME QWEN_HOME GOOSE_PATH_ROOT KIMI_CODE_HOME VIBE_HOME CLAUDE_PROJECT_DIR CLAUDE_CONFIG_DIR
passed=0; failed=0
check() { local label=$1; shift; if "$@" >"$dir/out" 2>&1; then passed=$((passed + 1)); echo "ok   $label"; else failed=$((failed + 1)); echo "FAIL $label"; head -5 "$dir/out"; fi; }
not() { ! "$@"; }
all="claude codex copilot gemini antigravity cursor hermes opencode qwen goose kimi vibe"

mkdir -p "$HOME/.claude" "$HOME/dots" "$HOME/.codex" "$HOME/.hermes" "$HOME/.gemini"
printf '{\n  // kept\n  "model": "m",\n  "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "bell"}]}]}\n}\n' >"$HOME/dots/claude.json"
ln -s ../dots/claude.json "$HOME/.claude/settings.json"; chmod 640 "$HOME/dots/claude.json"
printf 'model = "m"\n\n[mcp_servers.other]\ncommand = "x"\n' >"$HOME/.codex/config.toml"
printf 'model: m\nmcp_servers:\n  other:\n    command: x\n' >"$HOME/.hermes/config.yaml"
# On a Mac nobody can say where a link leads, so such settings stay as they are.
if [ "$(uname)" = Darwin ]; then
    check "linked settings are left alone where a link can't be followed" bash -c "! '$moult' setup claude --yes </dev/null && test -L '$HOME/.claude/settings.json' && ! grep -q moult '$HOME/dots/claude.json'"
    rm "$HOME/.claude/settings.json"; cp -p "$HOME/dots/claude.json" "$HOME/.claude/settings.json"
fi
cp -rP "$HOME" "$dir/was"

for p in $all; do
    check "$p: without a terminal it shows the change and writes nothing" not "$moult" setup "$p" </dev/null
    grep -q '^+ ' "$dir/out" && grep -q -- '--yes' "$dir/out" || { failed=$((failed + 1)); echo "FAIL $p: and says how to go on"; }
done
check "nothing was written" diff -r "$dir/was" "$HOME"
check "and none counts as set up" not "$moult" setup claude --check
for p in $all; do
    check "$p: set up" "$moult" setup "$p" --yes </dev/null
    check "$p: found so" "$moult" setup "$p" --check
    check "$p: a second time changes nothing" bash -c "'$moult' setup $p --yes </dev/null | grep -q 'there already'"
done
rights() { ls -lL "$HOME/.claude/settings.json" | cut -c1-10; }
[ "$(uname)" = Darwin ] || check "a link stays a link" test -L "$HOME/.claude/settings.json"
check "and the file keeps its rights" test "$(rights)" = "-rw-r-----"
check "the store is there" "$moult" status

cd "$HOME/mill/deep" || exit 2
MOULT_SESSION=claude-mill "$moult" remember --kind rule --quote "never" "Never move the kettle." >/dev/null
python3 -I - "$HOME" "$dir" >"$dir/ran" 2>&1 <<'PY'
import json, re, subprocess, sys
home, made = sys.argv[1], []
def load(name):
    return json.loads(re.sub(r'(?m)^\s*//.*$', '', open(home + "/" + name).read()))
def tools(name, command, args):
    talk = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "moult_remember", "arguments": {"kind": "log", "text": "Came by with " + name, "scope": "project"}}}]
    out = subprocess.run([command, *args], input="".join(json.dumps(x) + "\n" for x in talk), capture_output=True, text=True, timeout=20).stdout
    print(name, "tools", "good" if "Remembered as #" in out else "BAD " + out[-200:])
def hook(name, command, say=lambda text: text, given="{}"):
    out = subprocess.run(["sh", "-c", command], input=given, capture_output=True, text=True, timeout=20)
    try: text = say(out.stdout)
    except Exception as why: text = "unreadable: %r" % why
    print(name, "hook", "good" if out.returncode == 0 and ("moult get" in text or "MOULT" in text) else "BAD " + out.stdout[-200:] + out.stderr[-200:])
s = load(".claude/settings.json")["hooks"]
hook("claude", s["SessionStart"][0]["hooks"][0]["command"])
print("claude", "others", "good" if s["Stop"][0]["hooks"][0]["command"] == "bell" else "BAD")
try:
    import tomllib
    c = tomllib.load(open(home + "/.codex/config.toml", "rb"))["mcp_servers"]
    tools("codex", c["moult"]["command"], c["moult"]["args"]); print("codex", "others", "good" if c["other"]["command"] == "x" else "BAD")
except ImportError: print("codex tools not read: this python has no tomllib")
hook("codex", load(".codex/hooks.json")["hooks"]["SessionStart"][0]["hooks"][0]["command"])
for name, file in [("copilot", ".copilot/mcp-config.json"), ("gemini", ".gemini/settings.json"), ("antigravity", ".gemini/config/mcp_config.json"), ("cursor", ".cursor/mcp.json"), ("qwen", ".qwen/settings.json"), ("goose", ".agents/plugins/moult/.mcp.json"), ("kimi", ".kimi-code/mcp.json")]:
    m = load(file)["mcpServers"]["moult"]; tools(name, m["command"], m["args"])
m = load(".config/opencode/opencode.json")["mcp"]["servers"]["moult"]["command"]; tools("opencode", m[0], m[1:])
hook("copilot", load(".copilot/hooks/moult.json")["hooks"]["sessionStart"][0]["command"], lambda t: json.loads(t)["additionalContext"])
hook("cursor", load(".cursor/hooks.json")["hooks"]["sessionStart"][0]["command"], lambda t: json.loads(t)["additional_context"])
hook("gemini", load(".gemini/settings.json")["hooks"]["SessionStart"][0]["hooks"][0]["command"], lambda t: json.loads(t)["hookSpecificOutput"]["additionalContext"])
hook("antigravity", load(".gemini/config/hooks.json")["moult"]["SessionStart"][0]["command"], lambda t: json.loads(t)["injectSteps"][0]["systemMessage"]["systemMessage"])
q = load(".qwen/settings.json")["hooks"]
hook("qwen", q["SessionStart"][0]["hooks"][0]["command"], given='{"session_id": "q", "source": "startup"}')
print("qwen", "events", "good" if sorted(q) == ["PreCompact", "PreToolUse", "SessionStart", "UserPromptSubmit"] else "BAD")
try:
    k = tomllib.load(open(home + "/.kimi-code/config.toml", "rb"))["hooks"]
    hook("kimi", next(one["command"] for one in k if one["event"] == "SessionStart"), lambda t: json.loads(t)["hookSpecificOutput"]["additionalContext"])
    print("kimi", "events", "good" if [one["event"] for one in k] == ["SessionStart", "UserPromptSubmit", "PreToolUse"] else "BAD")
    v = tomllib.load(open(home + "/.vibe/config.d/moult.toml", "rb"))["mcp_servers"][0]; tools("vibe", v["command"], v["args"])
    k = tomllib.load(open(home + "/.vibe/hooks.toml", "rb"))["hooks"]
    hook("vibe", next(one["command"] for one in k if one["type"] == "session_start"), lambda t: json.loads(t)["hook_specific_output"]["additional_context"])
    print("vibe", "events", "good" if [(one["name"], one["type"]) for one in k] == [("moult-start", "session_start"), ("moult-prompt", "pre_agent"), ("moult-tool", "pre_tool")] else "BAD")
except NameError: pass
g = load(".agents/plugins/moult/hooks/hooks.json")["hooks"]
print("goose", "plugin", "good" if list(g) == ["PreToolUse"] and load(".agents/plugins/moult/plugin.json")["name"] == "moult" else "BAD")
y = open(home + "/.hermes/config.yaml").read()
hook("hermes", json.loads(re.search(r'- command: (".*")', y).group(1)), lambda t: json.loads(t)["context"], '{"extra": {"is_first_turn": true}}')
tools("hermes", json.loads(re.search(r'command: (".*")', y).group(1)), json.loads(re.search(r'args: (\[.*\])', y).group(1)))
PY
while read -r line; do check "$line" bash -c "[[ '${line//\'/}' != *BAD* && '${line//\'/}' != *Error* ]]"; done <"$dir/ran"
check "every program was tried" test "$(grep -c 'good$' "$dir/ran")" -ge "$(grep -q "no tomllib" "$dir/ran" && echo 19 || echo 26)"
check "each writes under its own name, from the project above" bash -c "'$moult' search 'came by' --limit 20 --scope project:mill 2>/dev/null; '$moult' list --author gemini-mill | grep -q 'gemini-mill: Came by'"
cd "$dir" || exit 2
# The one step that is the user's, as Claude Code itself writes it.
added() { python3 -I -c 'import json, sys; json.dump({"userID": "private-word", "mcpServers": {"moult": {"type": "stdio", "command": sys.argv[2], "args": ["mcp", "--as", "claude"], "env": {}}} if sys.argv[2] else {}}, open(sys.argv[1], "w"), indent=2)' "$HOME/.claude.json" "$1"; }
says() { local want=$1; shift; "$moult" setup "$@" </dev/null >"$dir/says" 2>&1; grep -q -- "$want" "$dir/says" && ! grep -q private-word "$dir/says"; }
check "claude: without its file, --check says that it can't tell" says "yours    this can't be seen" claude --check
added ""; check "claude: --check says that the command wasn't run" says "yours    not done, by .*claude.json: claude mcp add" claude --check
added "$moult"; cp "$HOME/.claude.json" "$dir/added"; check "claude: and that it was" says "ok       the server moult in" claude --check
added /old/moult; check "claude: or that another one stands there" says "started in another way" claude --check
cp "$dir/added" "$HOME/.claude.json"; check "claude: elsewhere it can't tell" env CLAUDE_CONFIG_DIR="$dir/c" bash -c "'$moult' setup claude --check | grep -q \"this can't be seen\""
check "cursor: what was done by hand is named" says "turn them on again" cursor --undo --yes
check "and a file with nothing left in it" grep -q "Nothing is left in this file.*cursor" "$dir/says"
check "opencode: the line in AGENTS.md too" says "take it out" opencode --undo --yes
check "claude: the command to take the server out is named" says "claude mcp remove --scope user moult" claude --undo --yes
check "and a file that holds the user's own isn't called empty" not grep -q "Nothing is left" "$dir/says"
check "and Claude Code's own file is only read" cmp "$dir/added" "$HOME/.claude.json"
added ""; "$moult" setup claude --yes </dev/null >/dev/null 2>&1
check "claude: without the server, --undo asks for no command" bash -c "! '$moult' setup claude --undo --yes </dev/null | grep -q 'mcp remove'"
rm "$HOME/.claude.json"
for p in $all; do check "$p: taken out" "$moult" setup "$p" --undo --yes </dev/null; done
check "the user's own settings are as they were" bash -c "cmp '$dir/was/.claude/settings.json' '$HOME/.claude/settings.json' && cmp '$dir/was/.codex/config.toml' '$HOME/.codex/config.toml' && cmp '$dir/was/.hermes/config.yaml' '$HOME/.hermes/config.yaml'"
check "nothing of Moult is left in any" not grep -rq moult "$HOME/.claude" "$HOME/dots" "$HOME/.codex" "$HOME/.copilot/mcp-config.json" "$HOME/.gemini" "$HOME/.cursor" "$HOME/.hermes" "$HOME/.config" "$HOME/.kimi-code" "$HOME/.vibe" "$HOME/.qwen" "$HOME/.agents/plugins/moult/.mcp.json" "$HOME/.agents/plugins/moult/plugin.json" "$HOME/.agents/plugins/moult/hooks"
check "and the notes stay" "$moult" status
echo mine >"$HOME/.cursor/mcp.json.moult-new"; "$moult" setup cursor --yes </dev/null >/dev/null 2>&1
check "a file of the user's beside the settings is left alone" grep -qx mine "$HOME/.cursor/mcp.json.moult-new"
check "and nothing else stays beside them" bash -c "[ \"\$(ls '$HOME/.cursor' | grep -c new)\" = 1 ]"
# Codex has two files. The second can't be written: beside a name this long there is no room for another.
two="$dir/two"; long="$two/$(printf 'x%.0s' $(seq 245)).json"; mkdir -p "$two/.codex"; echo 'model = "m"' >"$two/.codex/config.toml"; echo '{}' >"$long"
if ln -s "$long" "$two/.codex/hooks.json" && [ "$(uname)" = Linux ]; then
    check "if the second file can't be written, setup fails" not env -u CODEX_HOME HOME="$two" "$moult" setup codex --yes --dir "$two/s" </dev/null
    cp "$dir/out" "$dir/why"
    check "and says which" grep -q "xxx.json: can't be written" "$dir/why"
    check "and the first is as it was" test "$(cat "$two/.codex/config.toml")" = 'model = "m"'
fi
echo '{broken' >"$HOME/.cursor/mcp.json"
check "settings that can't be read are left alone" not "$moult" setup cursor --yes </dev/null
check "with their text as it was" grep -qx '{broken' "$HOME/.cursor/mcp.json"
# Homebrew: each version in a folder of its own, a link that stays, and the old folder goes with an upgrade.
brew="$dir/brew"; cellar="$brew/Cellar/moult"; mkdir -p "$cellar/0.3.0/bin" "$brew/bin" "$dir/b"; cp "$moult" "$cellar/0.3.0/bin/moult"
at() { env PATH="$brew/bin:$PATH" HOME="$dir/b" "$@" </dev/null; }
settings() { grep -rl moult "$dir/b" --include='*.json' --include='*.toml' --include='*.yaml'; }
check "without a link that lasts, setup refuses the folder of one version" not at "$cellar/0.3.0/bin/moult" setup codex --yes
check "and writes nothing" test ! -e "$dir/b/.codex"
ln -s ../Cellar/moult/0.3.0/bin/moult "$brew/bin/moult"
for p in $all; do
    check "$p: set up from Homebrew by its name" at moult setup "$p" --yes
    at "$cellar/0.3.0/bin/moult" setup "$p" --yes >"$dir/same" 2>&1
    check "$p: called in the folder of the version, it is the same" grep -q "there already" "$dir/same"
done
mv "$brew/bin/moult" "$dir/link"
check "without the link, what is there can still be looked at" at "$cellar/0.3.0/bin/moult" setup
check "and be taken out" at "$cellar/0.3.0/bin/moult" setup codex --undo --yes
check "all of it" not grep -rq moult "$dir/b/.codex"
mv "$dir/link" "$brew/bin/moult"; at moult setup codex --yes >/dev/null 2>&1
check "every file starts the link" test "$(settings | wc -l)" -ge 11
check "and none names the folder of a version" not grep -rq Cellar "$dir/b"
upgrade() { mkdir -p "$cellar/$2/bin"; cp "$moult" "$cellar/$2/bin/moult"; ln -sfn "../Cellar/moult/$2/bin/moult" "$brew/bin/moult"; rm -rf "${cellar:?}/$1"; }
upgrade 0.3.0 0.3.1
for p in $all; do check "$p: still set up after an upgrade" at moult setup "$p" --check; done
hook=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["hooks"]["SessionStart"][0]["hooks"][0]["command"])' "$dir/b/.claude/settings.json")
check "and its hook still runs" bash -c "HOME='$dir/b' sh -c \"\$1\" </dev/null | grep -q moult" - "$hook"
# What 0.3.0 wrote: the folder itself, which is gone by now.
settings | while read -r file; do python3 -I -c 'import sys; p, a, b = sys.argv[1:]; s = open(p).read(); assert a in s; open(p, "w").write(s.replace(a, b))' "$file" "$brew/bin/moult" "$cellar/0.3.0/bin/moult"; done
for p in $all; do
    at moult setup "$p" --check >"$dir/gone" 2>&1 && check "$p: an entry whose program is gone isn't good" false
    check "$p: and the program is named" grep -q "isn't there any more: $cellar/0.3.0/bin/moult" "$dir/gone"
    check "$p: setup mends it" at moult setup "$p" --yes
    check "$p: and it is good again" at moult setup "$p" --check
done
check "nothing of the old folder is left" not grep -rq Cellar "$dir/b"
for p in $all; do check "$p: and all of it goes" at moult setup "$p" --undo --yes; done
check "every word of it" test -z "$(settings)"
at moult setup codex --yes >/dev/null 2>&1; toml="$dir/b/.codex/config.toml"
python3 -I -c 'import sys; p, own = sys.argv[1:]; s = open(p).read(); t = "[mcp_servers.moult]"; assert t in s and own in s; open(p, "w").write(s.replace(own, "/gone/moult").replace(t, "[mcp_servers.other]\ncommand = \"/bin/sh\"\n\n" + t))' "$toml" "$brew/bin/moult"
at moult setup codex --check >"$dir/gone" 2>&1; check "codex: its own missing program is named behind a table of the user's" grep -q "any more: /gone/moult" "$dir/gone"
sed -i.was 's#"/bin/sh"#"/gone/other"#' "$toml"; at moult setup codex --check >"$dir/gone" 2>&1
check "codex: and the user's own isn't" not grep -q "any more: /gone/other" "$dir/gone"
rm -r "$dir/b/.codex"
# Other ways to keep the Cellar. Each writes a path that isn't the folder of a version.
wrote() { at "$1" setup codex --yes >"$dir/out2" 2>&1 && grep -qF "\"$2\"" "$toml"; local rc=$?; rm -rf "$dir/b/.codex"; return $rc; }
mkdir -p "$dir/disk/Cellar/moult/1/bin" "$dir/far/bin" "$dir/own" "$dir/Cellar/moult/build" "$dir/Cellar/a/brew/bin" "$dir/Cellar/a/brew/Cellar/moult/1/bin"
for to in "$dir/disk/Cellar/moult/1/bin" "$dir/Cellar/moult/build" "$dir/Cellar/a/brew/Cellar/moult/1/bin"; do cp "$moult" "$to/moult"; done
ln -s "$dir/disk/Cellar" "$dir/far/Cellar"; ln -s ../Cellar/moult/1/bin/moult "$dir/far/bin/moult"; ln -s "$dir/disk/Cellar/moult/1/bin/moult" "$dir/own/moult"
ln -s ../Cellar/moult/1/bin/moult "$dir/Cellar/a/brew/bin/moult"
check "a Cellar on another disk: the link that was called" wrote "$dir/far/bin/moult" "$dir/far/bin/moult"
check "a link of the user's own" wrote "$dir/own/moult" "$dir/own/moult"
check "a folder that is just called Cellar" wrote "$dir/Cellar/moult/build/moult" "$dir/Cellar/moult/build/moult"
check "Homebrew below a folder called Cellar" wrote "$dir/Cellar/a/brew/bin/moult" "$dir/Cellar/a/brew/bin/moult"
# Without any link on the way to it, as in /opt/homebrew. On a Mac the folder of mktemp has one.
real=$(cd "$cellar" && pwd -P); check "the folder of a version by its real name" bash -c 'HOME="$1" "$2/0.3.1/bin/moult" setup codex --yes && grep -qF "\"$3\"" "$4"' - "$dir/b" "$real" "$(cd "$brew/bin" && pwd -P)/moult" "$toml"
rm -rf "$dir/b/.codex"
# A name relative to share points to the version, even when its spelling doesn't.
# It starts from the folder's real name, which on a Mac isn't the one of mktemp.
mkdir -p "$cellar/0.3.1/share" "$cellar/0.3.1/bin"
rm "$brew/bin/moult"
check "from share without a lasting link, refuse to write settings" not bash -c 'cd "$1" && HOME="$2" ../bin/moult setup codex --yes' - "$cellar/0.3.1/share" "$dir/b"
check "the refused call wrote no settings" test ! -e "$toml"
ln -s ../Cellar/moult/0.3.1/bin/moult "$brew/bin/moult"
check "from share with a lasting link, write that link" bash -c 'cd "$1" && HOME="$2" ../bin/moult setup codex --yes && grep -qF "\"$3\"" "$4"' - "$cellar/0.3.1/share" "$dir/b" "$(cd "$brew/bin" && pwd -P)/moult" "$toml"
rm -rf "$dir/b/.codex"
check "do not record a called link spelled with a dot" not at "$dir/own/./moult" setup codex --yes
check "the dotted call wrote no settings" test ! -e "$toml"
# A plugin or a bundle starts the server before anybody made a store.
hello='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"1"}}}'
fresh() { mkdir -p "$dir/$1"; echo "$hello" | env -u MOULT_DIR -u XDG_DATA_HOME HOME="$dir/$1" "${@:2}" >/dev/null 2>&1; }
fresh new "$moult" mcp --as desktop
check "a server makes the usual store if there is none" "$moult" check --dir "$dir/new/.local/share/moult/store"
fresh new "$moult" mcp --as desktop
check "and leaves it alone the next time" "$moult" check --dir "$dir/new/.local/share/moult/store"
mkdir -p "$dir/first"; echo "$hello" | env -u MOULT_DIR -u XDG_DATA_HOME HOME="$dir/first" "$moult" mcp --as desktop >/dev/null 2>&1; mv "$dir/first/.local/share/moult/store" "$dir/first/elsewhere"
fresh first "$moult" mcp --as desktop
check "a store that was moved away is missed, not made anew" test ! -e "$dir/first/.local/share/moult/store"
fresh bare "$moult" mcp
first="$dir/quiet"; mkdir -p "$first"
lone() { env -u MOULT_DIR -u XDG_DATA_HOME HOME="$first" "$moult" hook "$@" </dev/null; }
check "before the first store the hook at the start says so calmly" bash -c "[ \"\$1\" != \"\${1#*no store yet}\" ]" - "$(lone start --as claude)"
for p in copilot cursor gemini antigravity; do
    check "$p: in the form that it reads" python3 -I -c 'import json, sys; assert "no store yet" in str(json.loads(sys.argv[1]))' "$(lone start --as $p)"
    check "$p: and so is a wrong call" python3 -I -c 'import json, sys; assert "SET UP WRONGLY" in str(json.loads(sys.argv[1]))' "$(env -u XDG_DATA_HOME MOULT_DIR="$first/x" "$moult" hook strat --as $p </dev/null)"
done
check "hermes: at the first prompt, in its form" python3 -I -c 'import json, sys; assert "no store yet" in json.loads(sys.argv[1])["context"]' "$(echo '{"extra": {"is_first_turn": true}}' | env -u MOULT_DIR -u XDG_DATA_HOME HOME="$first" "$moult" hook prompt --as hermes)"
check "and the others say nothing" test -z "$(lone prompt --as claude; lone tool --as claude; lone compact --as claude)"
mkdir -p "$first/.local/share/moult"
check "but it misses one that is gone" bash -c "env -u MOULT_DIR -u XDG_DATA_HOME HOME='$first' '$moult' hook start --as claude </dev/null | grep -q 'NO STORE'"
fresh named "$moult" mcp --as desktop --dir "$dir/named/gone"
fresh told env MOULT_DIR="$dir/told/gone" "$moult" mcp --as desktop
check "but makes none that was named, or without a program's name" bash -c "[ -z \"\$(ls -A '$dir/bare' '$dir/named' '$dir/told' | grep -v ':$' | grep .)\" ]"
echo; if [ $failed = 0 ]; then echo "PASS: $passed cases"; else echo "FAILED: $failed, and $passed passed"; exit 1; fi
