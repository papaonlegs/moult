# Moult over SSH

Keep the store on the machine that runs OpenSSH. The agents use SSH for the six
MCP tools and for their hooks. It has to be ordinary OpenSSH, which reads the
account's `authorized_keys`; Tailscale's own SSH doesn't.

## Add a key on the server

Put the agent's public key on the server and run this as the store's Unix user.

```sh
moult remote add mill-agent mill-agent.pub --from 100.64.20.21 --project mill
moult remote list
```

`--from` is where the key may be used from: the agent's address, IPv4 or IPv6, or
a network like `10.1.0.0/16`. A tailnet is one good way to have a fixed address,
not the only one. If the address changes, say `--from any`: then the key alone
decides, and whoever has it gets in from anywhere. Moult shows the key
line and asks for a code at a terminal. OpenSSH restricts the key to Moult's
forced command and to that source. Moult keeps the preceding keys file
as `authorized_keys.moult-before` in the same private SSH directory.

The key's author is `mill-agent`. The optional project on the key takes
precedence over the project in the agent settings. The credential list lives in
the SSH directory, outside the store and its backups. The list shows the author,
the key fingerprint and when it was last used.

## Set up the agent

Run this on the server and copy the printed settings into the agent's files.

```sh
moult setup claude --remote user@tailnet-host --project mill
```

Use the same SSH destination or alias that the agent will use and configure that
alias to select the agent's key. The `--project` here supplies a project for an
unpinned key. Without a project in either place, the tools use shared notes by
default. The agent host needs SSH and the generated settings. Rules with your
authority still require your confirmation at a terminal on the server.

When a hook cannot reach Moult, it says “Moult can't be reached. Rules you were
given still hold; there may be newer ones. Tell the user.” Before a step it adds that
the step was not checked against your guards. The step runs all the same, also if its
guard is `--strict`, because the agent's machine has no list of them. Tools report an
error. A disconnected write may already be in the store. Within ten minutes,
sending the same note again gives the earlier number if that note still holds.
If it was replaced, withdrawn, disputed or closed, the ordinary write rules
decide what happens.

## Remove access

```sh
moult remote revoke mill-agent
```

Type the code at the server terminal. An already open MCP channel ends at the
next request. All connections using the same credential share a limit of 60
writes in a minute. A batch counts each requested note.

Every credential can read the whole store, including other projects. Whoever
has the agent's host has its key. The server account can read the store and
the credential list.

## Several conversations with one key

They are one author with one status. Claude Code, Codex and Hermes say which
conversation a hook is for, so a new rule reaches each of them. With other programs,
and for changes to notes that aren't rules, the first conversation to ask hears it
and the others don't. Give each agent its own key.
