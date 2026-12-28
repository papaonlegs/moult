# Moult for Claude Code

Install Moult and put it on `PATH`. If you have no store yet, the plugin makes one.
In Claude Code, run:

```text
/plugin marketplace add papaonlegs/moult
/plugin install moult@moult
```

Use the plugin by itself. If you also run `moult setup claude`, both sets of
hooks speak. Remove an earlier setup with `moult setup claude --undo`.
If you added a user-scoped MCP server by hand, remove it with
`claude mcp remove --scope user moult`.

[Claude Code plugin documentation](https://code.claude.com/docs/en/plugins/install)
