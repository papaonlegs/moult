# Moult in the Agent Plugins format

This folder is Moult as a package in the format
[Agent Plugins 1.1.0](https://agent-plugins.org/specification): the MCP server,
the [skill](../../../docs/skill.md) and three hooks. No program was tried with it.
If your program is Claude Code, Codex or Copilot's terminal, take the plugin that
is made for it, or use `moult setup`. Don't use two of these at once, or both
speak.

## To set up

1. Install Moult and put it on `PATH`. The hooks need `sh`.
2. Make the store once, if you have none: `moult init`.
3. Set `MOULT_SESSION` and `MOULT_PROJECT` in the environment of your program,
   such as `agent-mill` and `mill`.
4. Load this folder as your program's documentation says.

Step 3 is needed because the package doesn't know which program loads it, and a
program starts a plugin's processes in the plugin's own folder. So the server and
the hooks get no `--as`, and Moult guesses neither a name nor a project:

- **Without `MOULT_SESSION`** the tools only read. Nothing can be stored.
- **Without `MOULT_PROJECT`** the session gets shared notes and rules only. A
  project's rules are not given, and its guards don't act.

Whether a program hands its environment on to a plugin is up to the program. The
names hold for every project in which that environment is used.

## What gets lost

The format knows less than our own plugins use:

- **No "ask the user" before a step.** It knows only allow and deny. A guard that
  would have you asked stops the step instead, and the agent is told to ask you.
- **No text beside a step.** A rule with a `--trigger` is not repeated before the
  call that it fits. Nor is the session told if Moult couldn't check a step.
- **Nothing at a compaction.** There is no event for it, so your rules are not
  given again after one, unless the program starts a new session then.
- **A guard reads the program's own names** for a tool and its input. Where a
  program names a command or a path in a way that Moult doesn't know, the guard
  doesn't see it.

A guard helps against mistakes and is no lock: [guards](../../../docs/guards.md).
