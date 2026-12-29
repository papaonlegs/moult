# Moult in the Agent Plugins format

This folder is Moult as a package in the format
[Agent Plugins 1.1.0](https://agent-plugins.org/specification): the MCP server,
the [skill](../../../docs/skill.md) and three hooks. No program was tried with it.
If your program is Claude Code, Codex or Copilot's terminal, take the plugin that
is made for it, or use `moult setup`. Don't use two of these at once, or both
speak.

## To set up

1. Install Moult and put it on `PATH`.
2. Load this folder as your program's documentation says.

A program starts a plugin's processes in the plugin's own folder. It tells a hook
where the agent works, but not the server. So:

- **The hooks** know the project: they give its rules, and its guards act.
- **The server** doesn't. It can store and find notes, but keeps none for the project
  alone, and it runs under another name than the hooks. An agent's own status isn't
  given back to it at the next start then.

To have both under one name, set `MOULT_SESSION` and `MOULT_PROJECT` in the
environment of your program, such as `agent-mill` and `mill`. Whether a program hands
them on is up to the program, and they hold for every project in which it is used so.

If a program doesn't tell a hook where the agent works, the session is given the rules
of all your projects, and the guards of all of them act.

## What gets lost

The format knows less than our own plugins use:

- **No "ask the user" before a step.** It knows only allow and deny. A guard that
  would have you asked stops the step instead, and the agent is told to ask you.
- **No text beside a step.** A rule with a `--trigger` is not repeated before the
  call that it fits. Nor is the session told if Moult couldn't check a step.
- **Nothing at a compaction.** There is no event for it, so your rules are not
  given again after one, unless the program starts a new session then.
- **Nothing if Moult isn't installed.** The hooks fail then, and whether you hear of
  it is up to the program.
- **A guard reads the program's own names** for a tool and its input. Where a
  program names a command or a path in a way that Moult doesn't know, the guard
  doesn't see it.

A guard helps against mistakes and is no lock: [guards](../../../docs/guards.md).
