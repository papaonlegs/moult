# Your program and Moult

`moult setup NAME` shows what it would change in the program's settings, asks,
and writes it. It changes nothing else in them: comments, order and other entries
stay, a link stays a link, and settings that it doesn't fully understand are left
alone, with the entry printed for you to put in. `--check` says what is there and
what is missing, names an entry whose program is gone, and says `off` if a switch in
those settings turns the hooks off. `moult setup` without a name lists the programs, and
says `partly` if one of Moult's entries is missing in a program's settings. For Claude
Code `--check` also looks
in `~/.claude.json` whether you ran the command that adds the server; with
`CLAUDE_CONFIG_DIR` set it can't tell. `--undo` takes Moult out again, and names what it
can't take back: that server, a setting that you changed in Cursor, a line in OpenCode's
`AGENTS.md`, and files that have nothing left in them. `--yes` doesn't ask. With `--dir
FOLDER` the program gets a store of its own. On a Mac, `setup` can't tell where a
link leads: settings that are a link stay as they are, and you put the printed
entry in yourself. If you switched Moult's server off in the program's settings
(`disabled`, or `enabled = false`), setup leaves that so and changes nothing. What you
added to Moult's entry, like `env` or a time limit, stays too. If the entry has to be
written anew, for another store or project, or if you changed its `tools` or `matcher`,
setup stops and says so: take that out, run setup, and put it back. `--undo` takes the
entry out with what you added.

With Homebrew, the entry names the link in Homebrew's `bin`, which stays the same
from version to version. Moult 0.3.0 named the folder of its own version instead,
which Homebrew deletes with an upgrade: run `moult setup NAME` once more, and it puts
the link in. For Claude Code, also take the old server out with `claude mcp remove
--scope user moult` and add it again with the line that setup ends with.

One setup serves all your projects. A session is called after its program and its
project, like `claude-mill`: the project is the nearest folder above it with a
`.git`. `MOULT_SESSION` and `MOULT_PROJECT` in the program's environment say
otherwise, if you want two sessions in one project told apart.

## Try it: does an open session notice a correction?

Five minutes, in a folder of a project, with a program that `moult setup` has set up.

1. Store something made up, in a terminal:
   `moult remember --kind fact --key test/pump "The test pump runs at 3 bar."`
2. Start a session in the same folder and ask: "Look in Moult: at what pressure does the
   test pump run?" It should say 3. Leave the session open.
3. Correct it in the terminal, with the same key:
   `moult remember --kind fact --key test/pump "The test pump runs at 5 bar."`
   It answers that the new note takes the place of the old one.
4. Ask the open session: "And now?" It should look again and say 5.
5. End the note with `moult withdraw ID`; the number is the one from step 3.

Moult's part is one sentence to the session: that a note it was given has been replaced,
and by which. Where the table below says "news at a prompt", it comes with your question
in step 4; elsewhere with the session's next call of a Moult tool, so say "Look in Moult
again" there. What the model makes of it is up to the model.

If step 2 finds nothing, `moult setup NAME --check` says what is missing, and which store the
program uses; the terminal has to use the same. Only what the session was given is reported:
a note that it never read can change without a word.

## On another machine

`moult setup PROGRAM --remote HOST` prints the SSH MCP entry and the hooks that
the program supports. Copy those settings to the agent's machine. A hook reports
when Moult cannot be reached. OpenCode uses the MCP tools for context. [SSH setup](remote.md)
With `--remote http://HOST:PORT` they are the settings for `moult serve`.
[HTTP setup](http.md)

## Project and session names

Two repositories with the same folder name get separate project names, such as `mill` and
`mill-2`. Moult can't tell whether the second is another project, or the first one after its
folder was moved or its repository got another address. So until you decide:

- Your own rules, corrections and refusals for `mill`, with their guards, hold in `mill-2`
  as well, just as they stand in `mill`. That is so too for one that you confirm later, and
  for those of the projects that you joined with `mill`.
- Permissions, notes and all that sessions reported show in `mill-2` only if they are from
  before `mill` came into Moult's list of projects.

`moult project join mill-2 mill` makes them one project, `moult project apart mill-2` says that
it is one of its own. Both ask for a code. `apart` first shows the rules that end there, and
those that you changed since and that hold there again as they stood before.
The first session in `mill-2` is told of this once; `moult project` and `moult doctor` name it
until you decide. Into the `AGENTS.md` of `mill-2` comes no rule that is there only until then.

For two projects that Moult 0.6.4 or older told apart nothing changes: the second reads all
that was there when it came, and nothing later. A repository that gets its first `origin`
stays the project it is, and so do its worktrees and clones. Moult knows it by the time at
which it was made, so another one that you clone to the same place later isn't taken for it.

These moments are in the file `projects.apart` in the store's folder. If it can't be read,
the guards of every project hold everywhere, no project is added, and `moult doctor` says
what to do.

**A submodule, or another repository inside of a project, is a project of its own:** it
has its own rules and notes. The guards of the repositories around it act there too. Over
SSH and HTTP they don't, because the folders are on the agent's machine, and neither do
they with `MOULT_PROJECT` or `--project`; make the rule one for every project if it has
to hold there.

**All worktrees of one Git repository are one project.** Their sessions share its
notes and rules, which is what you want for most of them. Moult doesn't note the
branch, so say it in the text, and give each branch a key of its own, such as
`branch/new-gate`, so that two worktrees don't replace each other's status. To keep
one apart, set `MOULT_PROJECT` for the programs in it.

Run `moult project` to list names. Use `moult project use mill` to choose the
project from a terminal, or `moult project use --auto` to resume automatic
selection. `moult project rename OLD NEW` changes the displayed name. A note keeps the
scope that it was stored with, so `moult get` goes on showing the first name there.
`moult project join FROM INTO` brings the two projects together. The terminal
asks for a code for each change. A rule from before two projects were told apart
holds in both. Replaced in the one that has the name, it stays as it was in the
other; withdrawn, it ends in both. Once it was replaced in the one, only `moult purge`
ends it in the other too. A choice holds for conversations that begin after
it: one that is open, or that you resume, keeps the project it has.

When Claude Code supplies a shared conversation ID, the first running session
uses a name like `claude-mill`, and the next gets a number. A resumed conversation
can reclaim a free name. `MOULT_SESSION` supplies a name explicitly.
When the hook and server have no verified shared identity, the program and
project share one name. `moult status` describes that fallback. Commands from a
verified Claude shell use the project's existing scope. Use
`moult remember --scope project` to write a project note there.

## What each one can do

Every program gets the six tools. The rest depends on what its hooks can pass on
to the model:

| | rules at the start | news at a prompt | before a compaction | before a tool call |
|---|---|---|---|---|
| Claude Code | yes, and after a compaction | yes | yes | yes |
| Codex CLI | yes, and after a compaction | yes | no | yes |
| GitHub Copilot, terminal and VS Code | yes | no | no | no |
| Gemini CLI | yes, not after a compaction | yes | no | no |
| Antigravity | yes | no | no | no |
| Cursor | yes, new conversations only | no | no | no |
| Hermes Agent | with the first prompt, those of every project | yes, also of every project | no | no |
| OpenCode | no | no | no | no |
| Qwen Code | yes, and after a compaction | yes | yes | yes |
| Goose | no | no | no | yes |
| Kimi Code | yes, not after a compaction | yes | no | yes |
| Mistral Vibe | yes, not after a compaction | yes | no | yes |

**Hermes doesn't say in which project a session works**, neither to a hook nor for
certain to the tools. So Moult gives it your rules of every project and says which
one each is for, or which ones if several projects share it. What you forbid in one
project comes in the same way. Rules for everywhere come first; if there isn't room for
all, it says how many are missing. What you allow in one project only isn't shown, and
notes kept for one project may not be found. That is so on the machine with the store.
From another machine a Hermes without a project gets only the rules for everywhere, and
is told so; name its project there with `--project` too.

If a Hermes is for one project, say so and none of that is needed:

```
moult setup hermes --project mill
```

It holds for all sessions of that Hermes, also if you run `moult setup hermes` again
without it; `--undo` takes it out. For another project take another profile of
Hermes: `HERMES_HOME=~/.hermes/profiles/barn moult setup hermes --project barn`.
`moult project use NAME` isn't enough there, because it goes by the folder.

Where it says no, the session has to ask by itself. Put this in the instructions
that the program always reads (`AGENTS.md`, or the program's own):

```
Before a task and after a compaction, call moult_context with what you are about to do.
```

## How much text a session gets

`moult status` says it for the project you are in: how many bytes a new session is
given at its start, and how many the descriptions of the tools take.

- **Tools:** at most 4,000 bytes, and at most 4,400 with [suggested notes](suggestions.md)
  turned on. Tests keep it so. Then the start has one line more, too.
- **Start:** a line when the store is empty. Your rules, permissions and open items
  make it longer: at most 6,000 bytes of them, and 10,000 with warnings and the
  session's own status. What doesn't fit is given as numbers to look up.
- **While working:** what the agent searches or asks for, and with a prompt what is
  new or changed among your rules.

## What we tried

| | version | tried how far |
|---|---|---|
| Claude Code | 2.1.358 | in a session |
| Codex CLI | 0.179.0 | in a session |
| Hermes Agent | 1.0.7 | in a session, with a build of 28 December 2026 (59f64e32) |
| OpenCode | 1.19.6 | in a session: the tools and the line in `AGENTS.md`; it has no start hook |
| Cursor's CLI | 2026.12.23 | it reads them, and calls the server ready; the hook not tried |
| GitHub Copilot CLI | 1.0.129 | in a session: the tools with their entry, the start hook with the plugin |
| Antigravity CLI | 1.6.4 | it reads them; the hook not tried |
| Gemini CLI | 0.74.1 | it reads them, but the server stayed off, because the folder wasn't trusted; the hooks not tried |
| Copilot in VS Code, Cursor's editor, Claude Desktop | | by their documentation only |

"In a session" means that a model was given the start hook's text, searched and
stored notes, with the very entries that `moult setup` writes. "It reads them" means
that the program itself lists the entry, or connects to it, without a model. The
rest follows the program's documentation as of 27 December 2026 and was run by
nobody here. If one of those doesn't work for you, please say so in an issue.

**Eight more, with settings written by hand:** Qwen Code, Goose, Pi, OpenClaw, Cline,
Kilo Code, Mistral Vibe and Kimi Code, each in a session with one model. `moult setup`
has learned Qwen Code, Goose, Kimi Code and Mistral Vibe since: what it writes was tried on
1 January 2027 with Qwen Code 0.34.0, Goose 1.64.0, Kimi Code 2.11.1 and Mistral Vibe 3.2.9
and a stand-in for the model. It reached the tools and was stopped by a guard. What was tried,
and why Crush isn't among them: [tests/programs](../tests/programs/README.md).

**Pi with a single prompt.** Pi connects its servers in the background, and by default
the model reaches their tools by a script of Pi's. In one of our runs a model said at the
first prompt that Moult's tools weren't there, and stored nothing. With
`"exposure": "direct"` in Moult's entry in `mcp.json` Pi waits for them, up to ten seconds
by its own [documentation](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/mcp.md).

**Two programs on one store.** Claude Code and Copilot's terminal worked on one made-up
store, once, in turns and with three prompts to one and two to the other. Copilot went
on from what Claude Code had left it. It gave the new port after Claude Code had
corrected it. When it was told another time than Claude Code had noted, it couldn't
replace that note and disputed it; Claude Code then named both and asked the user
which one holds. Neither would do what the user's rule forbids without a yes. In that
run Copilot had no start hook, because the test had put it into the project's
`.github/hooks`, and found the rule by a search. One run shows that it
can work, not how often. Other pairs weren't tried.

Over HTTP, with the settings that `moult setup PROGRAM --remote http://HOST:PORT`
prints and without a model: Claude Code 2.1.358, Gemini CLI 0.74.1, OpenCode 1.19.6
and Hermes Agent (a build of 24 September 2026) connected with their credential and
project. Codex CLI and Copilot's terminal ask for a login first, so whether they
connect wasn't seen. Cursor and Antigravity weren't tried over HTTP.

**The hooks for another machine,** over SSH and over HTTP, were started by the programs
themselves, with a stand-in for the model that saw your rule arrive: Claude Code
2.1.358, Codex CLI 0.180.0, Gemini CLI 0.74.1 and Copilot CLI 1.0.129; Hermes over SSH
only. `ssh` was a stand-in too. Cursor and Antigravity want a login first, so there we
only know from Cursor's program and from Antigravity's documentation that they give
the line to a shell, as it needs.

## What is written, by program

Below, `moult` stands for the full path of the program, which is what `setup`
writes.

**Claude Code.** Four hooks in `~/.claude/settings.json`, or in the folder that
`CLAUDE_CONFIG_DIR` names. The tools are yours to
add, because Claude Code writes that file itself all the time: `claude mcp add
--scope user --transport stdio moult -- moult mcp --as claude`.

**Codex CLI.** `[mcp_servers.moult]` in `~/.codex/config.toml`, between two
comments, and three hooks in `~/.codex/hooks.json`. Codex skips a new hook until you
trust it: type `/hooks`. That `codex mcp list` shows `Unsupported` under Auth is
right for a program on your own machine.

With llama.cpp as Codex's model server the model saw no tools of Moult in our run of
1 January 2027 (Codex CLI 0.180.0): Codex sends a server's tools as a group, and llama.cpp
leaves that group out. This meets every MCP server. llama.cpp has an
[open change](https://github.com/ggml-org/llama.cpp/pull/35972) for it.

**GitHub Copilot.** `mcpServers.moult` in `~/.copilot/mcp-config.json`, and
`~/.copilot/hooks/moult.json`. The terminal and VS Code share them. The terminal runs
that hook in every folder, also in one that you haven't told it to trust (tried with
1.0.129), and so it does the plugin's. If you put the hook into a project's
`.github/hooks` yourself, it is skipped until you trust the folder: say yes when
Copilot asks, or add the folder to `trustedFolders` in `~/.copilot/config.json`.
Without it the session isn't given your rules.

**Gemini CLI.** `mcpServers.moult` and two hooks in `~/.gemini/settings.json`. It starts
no servers in a folder that you haven't told it to trust.

**Antigravity.** `mcpServers.moult` in `~/.gemini/config/mcp_config.json`, and
`moult` in `hooks.json` there.

**Qwen Code.** `mcpServers.moult` and four hooks in `~/.qwen/settings.json`, or in the
folder that `QWEN_HOME` names. It asks you before it uses one of Moult's tools.

**Goose.** A plugin of its own in `~/.agents/plugins/moult`: `plugin.json`, `.mcp.json` and
`hooks/hooks.json`. With `GOOSE_PATH_ROOT` it goes below that folder. Goose's `config.yaml`
stays as it is; Goose itself notes the plugin there. Its hooks pass nothing on to the
model, so your rules come by `AGENTS.md` or when the agent asks. Setup does this only on the
machine with the store: from another one Goose wouldn't obey a guard. If you made the hook
strict (`"on_failure": "block"`), setup leaves it alone. Only `--undo` takes it out, as it
would block steps once Moult is gone.

**Kimi Code.** `mcpServers.moult` in `~/.kimi-code/mcp.json`, and three hooks between two
comments in `config.toml` there, or in the folder that `KIMI_CODE_HOME` names. Before a tool
call it takes only a stop, so a guard works and a reminder isn't shown. If its hooks stand in
one value, `hooks = [...]`, setup leaves the file alone and says so.

**Mistral Vibe.** The tools in a file of their own, `~/.vibe/config.d/moult.toml`, because
Vibe rewrites its `config.toml`, and three hooks between two comments in `~/.vibe/hooks.toml`;
or both in the folder that `VIBE_HOME` names. A server named `moult` in your `config.toml` or
in a project's comes before that one, so take yours out if you want setup's. A guard works, a
reminder before a tool call isn't shown. Setup does this only on the machine with the store:
from another one Vibe wouldn't obey a guard. If the hook crashes, Vibe runs the step. To have
it stop then, put `strict = true` into the hook `moult-tool`; setup leaves such a hook
alone. Only `--undo` takes it out, as it would block steps once Moult is gone.

**Cursor.** `mcpServers.moult` in `~/.cursor/mcp.json`, and one hook in
`~/.cursor/hooks.json`. Cursor also runs Claude Code's hooks by default. If you set
up both, turn that off in its settings, or both speak. Users report in Cursor's forum that
the text of a hook at the start doesn't reach the agent in some versions; we haven't
checked it. Ask Cursor for your rules once, and use the line for `AGENTS.md` if it
doesn't know them.

**Hermes Agent.** `mcp_servers.moult` and one hook in `~/.hermes/config.yaml`. It
asks once whether the hook may run, in `hermes chat`. Hermes runs its hooks from a
program that serves all conversations, and doesn't tell them in which folder one
works. Its tool servers often run in the home folder. So Moult gives the rules of
every project there, as said [above](#what-each-one-can-do), and the tools keep notes
for a project only if they run in its repository.

**OpenCode.** `mcp.servers.moult` in `~/.config/opencode/opencode.json`. It runs no
commands as hooks, so use the line for `AGENTS.md` above.

**Any other.** `moult setup any` prints the usual entry. Put your program's name in place
of `agent`, and the entry into its settings for MCP servers. Claude Desktop and many
others take it like this:

```json
{ "mcpServers": { "moult": { "command": "/full/path/to/moult", "args": ["mcp", "--as", "agent"] } } }
```

A program that can run a command when a session starts can run `moult hook start
--as NAME` and give the model what it prints; `moult hook prompt --as NAME` prints
what changed since, and usually nothing. Give both the same name, and the server
too.

## As a plugin

Claude Code, Codex and Copilot's terminal can also take Moult as a plugin from this
repository. The program has to be on your PATH. The folders are in
`packaging/plugins/`, each with its two lines. Those for Claude Code and Copilot were
tried in one short session each, loaded from the folder: the start hook reached the
model, and the tools worked. Codex's was installed in Codex CLI 0.180.0 on 1 January
2027, with a stand-in for the model: the tools, your rules at the start and a guard
before a step work. Its hooks ran without their review there; yours wait until you
trust them in `/hooks`. Use a plugin or `moult setup`, not
both, or both speak. If there never was a store in the usual place, the server makes
one, and its first answer says so.

## The skill, and one package for other programs

The plugins carry a [skill](skill.md), a page that tells the agent how to work
with Moult. `moult setup` doesn't install it.

`packaging/plugins/common/` is a fourth package, in the format Agent Plugins
1.1.0: the server, the skill and three hooks. The format can't ask you before a
step, and it can't add a reminder there, so it does less than the plugins above.
Its server isn't told the project. [What it needs and what gets lost](../packaging/plugins/common/README.md), and
how far Qwen Code and OpenClaw take it.

## By hand

Without `--as`, a hook and the server take the session's name and the project from
`MOULT_SESSION` and `MOULT_PROJECT`, and the store from `MOULT_DIR`. For Claude Code,
with a name for one project, in that project's `.claude/settings.json`:

```json
{ "env": { "MOULT_SESSION": "quiet-heron", "MOULT_PROJECT": "mill" },
  "hooks": {
    "SessionStart":     [{ "hooks": [{ "type": "command", "command": "moult hook start" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "moult hook prompt" }] }],
    "PreCompact":       [{ "hooks": [{ "type": "command", "command": "moult hook compact" }] }],
    "PreToolUse":       [{ "hooks": [{ "type": "command", "command": "moult hook tool" }] }] } }
```

and in the project's `.mcp.json`:

```json
{ "mcpServers": { "moult": { "command": "moult", "args": ["mcp"],
    "env": { "MOULT_SESSION": "quiet-heron", "MOULT_PROJECT": "mill" } } } }
```

`moult setup` writes its own entry anew each time, so what you add to that entry
goes with the next `setup`, which shows it before. Set such variables for the program
itself.

The last hook is only of use if one of your rules has a `--trigger` or a
[guard](guards.md). Without `--as claude` a guard stops the step instead of asking. A session's
name says who wrote a note: two that share it count as one author.

## Standing rules and tool calls

A rule saved by the user with `--trigger trello` is shown after compaction
when it fits. With a crowded briefing, Moult gives triggered rules priority
and lists numbers for rules that did not fit. The trigger is matched against
the tool name and arguments, including a shell command, so either
`mcp__trello__create_card` or a Bash command containing `api.trello.com` can
bring the rule back in full.

**Claude Code.** `SessionStart` runs after compaction and accepts the briefing
as text. `PreToolUse` supplies matching rules as `additionalContext` beside
the result of the tool. Moult leaves the call free to run, unless you gave the
rule a [guard](guards.md). Commands executed
outside Claude Code and actions without a tool call bypass this hook.
[Claude Code hook reference](https://code.claude.com/docs/en/hooks)

**Codex CLI.** A trusted `SessionStart` hook for the root session runs after
compaction. A trusted `PreToolUse` hook supplies matching rules as
`additionalContext` for shell calls and MCP calls made by the model. Moult
leaves the call free to run, unless you gave the rule a [guard](guards.md). Direct
calls from an MCP App, hosted tools, and input sent to an existing shell through
`write_stdin` bypass this hook.
[Codex hook reference](https://developers.openai.com/codex/hooks)
