# Moult in the Agent Plugins format

This folder is Moult as a package in the format
[Agent Plugins 1.1.0](https://agent-plugins.org/specification): the MCP server,
the [skill](../../../docs/skill.md) and three hooks.
If your program is Claude Code, Codex or Copilot's terminal, take the plugin that
is made for it, or use `moult setup`. Don't use two of these at once, or both
speak.

It was tried in two programs, with a stand-in for the model. Qwen Code 0.34.0 takes all
of it: the tools (the model finds them by the program's own tool search), the skill, your
rules at the start, and a guard stops a step. OpenClaw
2026.12.23 takes only the skill, so connect the server there yourself.
[The test](../../../tests/programs/README.md) runs every week.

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
- **A guard sees what the program tells.** It reads the format's `tool_profile`
  (`shell`, `file.read`, `file.modify` and `mcp`) and the fields that Moult knows
  of the program's own input. Where a program sends no profile and names a
  command or a path in another way, the guard doesn't see it.
- **A guard on a server's tools may not fit.** The format gives the name of an MCP
  tool but not its server, and a program calls the tool what it likes. A guard with
  `--tool "mcp__mail__*"` acts only if your program names its tools so. To guard
  one, use the name that your program shows for it.

A guard helps against mistakes and is no lock: [guards](../../../docs/guards.md).
