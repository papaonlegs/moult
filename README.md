<img src="brand/moult-icon.svg" alt="" width="96">

# Moult

Notes that your AI agents share. Claude Code, Codex, Copilot and others write
down rules, decisions, promises and where their work stands, and the next session
finds them: one program, one folder on your machine, no account, and a server
only if agents on other machines are to share the notes over HTTP.
Written in [Rattle](https://github.com/anthropics/rattle), with proofs of who may
change a note and of what may be forgotten.

Moult keeps its store as a binary log in one folder. Leave the store files
untouched and use `moult search` to find notes. `moult export` writes Markdown
for reading or searching with `grep`, and `moult import` reads Markdown into
the store as source logs.

> **Status: experimental.** Our own trial, two days with two sessions, found it
> safe to keep on beside ordinary files, but **didn't show that it saves work**.
> The first outside review found grave faults, which are mended since. Keep the
> files that you have now.

## Install

It runs on Linux on x86-64 and, as an experiment, on Macs with Apple silicon. Keep
passwords out of it: it knows only some shapes of them, and any others stay in the
store as text ([limits](docs/limits.md)).

```sh
curl -fsSL https://raw.githubusercontent.com/papaonlegs/moult/main/install.sh | sh
```

or `brew install papaonlegs/tap/moult`. There are programs for Linux on x86-64
(processors since about 2013, x86-64-v3) and, **experimental**, for Macs with Apple
silicon (macOS 15 or later). The Mac program is made by another compiler,
[xymoxy's fork of Rattle](https://github.com/xymoxy/rattle/tree/a841c50c11ee0b7308b79d8dcfe4cc46de33b1bd) at commit
`a841c50c11ee`, and [the proofs cover less there](docs/proofs.md#the-program-for-macs).
The script checks the download against a checksum that it holds itself before it
unpacks anything, puts one file in `~/.local/bin`, and needs no `sudo`. For anything else: [build it](docs/building.md).

Later, `moult update` prints the line for a newer version, and `moult update --back`
puts the one before in place again ([updating](docs/updating.md)).

**On Windows** the Linux program works in WSL 2, if your agent runs in there too. Keep the
store on the Linux disk, where `moult setup` puts it, and not under `/mnt/c`: such a
drive can't close it to others. On 30 December 2026 we tried Moult 0.6.3 there (WSL
3.0.5, Ubuntu 24.04): the store, the question for the code in a classic console window,
and the hooks of one agent program, Goose. There is no program for Windows itself.
[What we didn't try](docs/limits.md#in-wsl).

## Set up your agent

```sh
moult setup              # which programs are here
moult setup claude       # shows what it would change, and asks
```

It ends with what is left for you to do by hand, such as one command for Claude Code
or `/hooks` in Codex. Then start a new session and ask it: "What does Moult know?"

It knows `claude`, `codex`, `copilot`, `gemini`, `antigravity`, `cursor`,
`hermes`, `opencode`, `qwen`, `goose`, `kimi` and `vibe`; for any other program that takes MCP servers, `moult
setup any` prints the entry. (MCP is how such programs are given tools.) `--check`
says what is there, for Claude Code also whether you ran that command. `--undo` takes
it out again, names what you have to take back yourself, and leaves your notes. What each program can do, and which of them we tried:
[docs/harnesses.md](docs/harnesses.md).

## Tested with

- **Programs:** Claude Code, Codex, GitHub Copilot, OpenCode, Hermes Agent,
  Qwen Code, Goose, Pi, OpenClaw, Cline, Kilo Code, Mistral Vibe, Kimi Code
- **Models:** Claude Haiku 5.5, Claude Sonnet 5.6, Claude Opus 5.6, GPT-6 Luna,
  GPT-6.2 Sol, MAI-Code-2-Flash, Qwen4-35B-A3B (4-bit), DeepSeek V4.1 Flash,
  Hy4.1 Flash, Muse Ember 1.1, MiMo V2.6 Flash

Tested by us in two short sessions each. DeepSeek V4.1 Flash, Hy4.1 Flash, Muse
Ember 1.1 and MiMo V2.6 Flash are the free ones that OpenCode offered under these names
on 29 December 2026. The names and the badge belong to their owners, who haven't
endorsed Moult.

The last eight programs were tested on 30 December 2026 with Moult 0.6.0 and one model,
Qwen4-35B-A3B (4-bit), in two short sessions each: Qwen Code 0.34.0, Goose 1.64.0,
Pi 1.12.0, OpenClaw 2026.12.23, Cline 3.0.77, Kilo Code 7.11.3, Mistral Vibe 3.2.9 and
Kimi Code 2.11.1. Of these `moult setup` knows Qwen Code, Goose, Kimi Code and Mistral Vibe; for the others `moult setup any`
prints the entry to paste. Whether a guard stops a step differs: see [docs/guards.md](docs/guards.md).

<a href="https://opencode.ai">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/opencode-works-with-a-dark-20.svg">
    <img alt="Works with OpenCode" src="docs/images/opencode-works-with-a-light-20.svg" height="20">
  </picture>
</a>

## The commands to begin with

```sh
moult rule "Never move the kettle."     # an instruction for every session; asks you, at a terminal
moult remember --kind fact "The copper kettle is in the cedar cellar."
moult search "cedar kettle"
moult remember --kind status --key pr/mill/7 "Tests pass. Next: a review."
moult now                               # where each piece of work stands
moult status                            # what you said last, and which sessions were told
moult project                           # which projects have names
moult project use mill                  # choose the project for this folder at a terminal
moult remote list                       # which agents may come from other machines
```

`moult help` lists the rest. Your agents have the same as six tools. Most programs
also give them your rules at the start, by a hook; with OpenCode and some others
the agent has to ask ([which](docs/harnesses.md#what-each-one-can-do)).

`moult feedback [feature|bug] TEXT...` prints a GitHub issue draft containing your
text, Moult version and system, plus a link to send it yourself on GitHub.
[Report security problems privately](https://github.com/papaonlegs/moult/security/advisories/new)
instead of filing a public issue.

## What it doesn't do

- It doesn't understand. Search goes by words: "car" doesn't find "vehicle".
- It doesn't make a model obey. A session reads your rules; nothing forces it to
  keep them. A [guard](docs/guards.md) can have you asked before a step, which helps
  against mistakes and is no lock.
- The store lives under one Unix account on one machine. Agents on other
  machines can use it over SSH or, inside a tailnet, over HTTP.
- It isn't a place for secrets. It knows some shapes of passwords and leaves those
  out; others pass.
- It doesn't replace your files, nor save time or tokens that we could show. Each
  session also has more to read.

All of them, and the faults that we know of: [docs/limits.md](docs/limits.md).

## More

- [How it works](docs/notes.md): notes, what is true now, age, trust, forgetting
- [Guards](docs/guards.md): a rule that stops a step, or asks you first
- [Checks](docs/checks.md): what ran against a rule of yours, looked at after the step
- [What waits for you](docs/waiting.md): open questions, promises and disputes in one view
- [Suggested notes](docs/suggestions.md): an agent offers you a note to keep; off until you turn it on
- [AGENTS.md](docs/agents-md.md): rules that you mark, for agents without Moult
- [Your program](docs/harnesses.md): what `moult setup` writes, and by hand
- [Moult over SSH](docs/remote.md), and [over HTTP](docs/http.md)
- [What is proved, tested and assumed](docs/proofs.md)
- [Backups](docs/backups.md)
- [Updating](docs/updating.md)
- [Building it yourself](docs/building.md)

## Licence

MIT.
