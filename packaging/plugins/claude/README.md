# Moult for Claude Code

Install Moult, put it on `PATH`, and run `moult init` if you need a first store.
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
