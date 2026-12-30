# Moult over HTTP

`moult serve` gives agents on other machines the six tools and the hooks over
HTTP. It is off until you start it. Take it where an agent can't use SSH, inside a
tailnet or on one host. Everywhere else [SSH](remote.md) is safer, because Moult
has no encryption of its own.

## On the machine with the store

Make a credential for each agent, at a terminal. It is shown once; Moult keeps
only its SHA-256, in a private folder beside the store.

```sh
moult remote add qwen-b --http --project mill
moult serve --listen 100.64.0.7
```

The server says where it listens, who may reach it and how many credentials
there are:

```
Moult listens on 100.64.0.7:7717, for this host and the tailnet, 1 credential.
```

Without `--listen` it is `127.0.0.1:7717`, for this host only. Without a
credential it doesn't start. It takes one address of this host's loopback or of a
tailnet; for any other, say `--listen-outside ADDRESS` and confirm it at the
terminal. Then the credential and all notes cross the network readable. It never
listens on all addresses at once. If agents use a name for the server, add it
with `--allowed-host NAME`.

The addresses of a tailnet, 100.64.0.0/10, are used by some internet providers as
well. If yours is one, use SSH.

## On the agent's machine

Run this on either machine and copy what it prints into the agent's settings:

```sh
moult setup claude --remote http://100.64.0.7:7717
```

Put the credential into `~/.config/moult/key`, readable by the agent's user
alone (`chmod 600`). The hooks read it there, so Moult has to be installed on the
agent's machine too. The tools take it from the environment, because the settings
shouldn't hold it: start the agent with
`MOULT_KEY="$(cat ~/.config/moult/key)"`.

When the server is busy, a hook asks a second time, and at a start also when the
line broke. If it has no whole answer within five seconds in all, it says that Moult
can't be reached and that there may be newer rules. A refused credential and a missing one
have sentences of their own. Before a step each of them adds that the step was not checked
against your guards. If Moult answers but can't read the store or a guard's part of
the step, it says that too.

A proxy in front of Moult that says 503 by itself after Moult has answered can cost a
session a piece of news: the second answer no longer has it. The rules come again at
the next start.

At a start or a prompt the hook sends only the conversation's id, not what you typed.
Before a tool call it sends the call, because your rules' triggers are looked up in
it on the server.

The hook shows the agent what the server says as a text and nothing else, so an
answer can't allow a command or change one. But whoever answers at that address
gets the credential. While `moult serve` is down, any user of the server's machine
can take its port. If you don't trust them all, use SSH, whose host key says who
answers.

## Whose notes

What an agent writes carries the credential's name, whatever the agent sends. So
give each agent its own: two sessions with one credential are one author. The
credential's project comes first, then the one that the settings send along
(`--project` of `setup`). Without either, the agent has shared notes only, and is
told so. Rules with your authority still need your confirmation at a terminal on
the server.

## Taking access away

`moult remote list` shows the credentials, and `moult remote revoke NAME` ends
one. It fails at its next request, on an open connection too.

## What it takes and what it refuses

At most 64 connections, 8 of them from one address; a head of 16 KiB within 5
seconds; a body of 1 MiB, read only after the credential was accepted; 60 writes
a minute for each credential. For the latest 200 conversations of each credential the
server keeps what they were told; an older one is given your rules again at its next
prompt. A request with an `Origin` header, which every web
page sends, is refused, and so is one that calls the server by a name it wasn't
given. Behind a proxy all callers have the proxy's address: they share the 8
connections, and only the credential tells them apart.

## Ending after a purge

A server that keeps running usually clears a purged text from its memory within half a
minute, but nothing guarantees that ([limits](limits.md)). `moult purge` and `moult
restore` tell you when one is running. They can't see a server that Moult 0.4.7 or older
started, so start a running `moult serve` again after an upgrade. With
`--end-after-purge` the server answers the requests that are under way, for at most 20
seconds, and ends. Its memory goes with it. It is off unless you ask for it.

**Moult doesn't start itself again.** Without a service manager the server stays
down, and the agents are told that Moult can't be reached. With systemd, a user
service in `~/.config/systemd/user/moult.service` looks like this:

```ini
[Unit]
Description=Moult over HTTP
StartLimitIntervalSec=0

[Service]
ExecStart=%h/.local/bin/moult serve --listen 100.64.0.7 --end-after-purge
Restart=always
RestartSec=1

[Install]
WantedBy=default.target
```

`StartLimitIntervalSec=0` matters: otherwise systemd gives up after a few starts in a
row. The server warns at its start if it doesn't look like a service of systemd.
It can't know whether `Restart=always` is set.

- Agents can't reach Moult between the end and the next start.
- It runs for at least five seconds, so purges in a row don't keep it from answering.
- A purge that isn't finished, because a file of the archive is damaged, doesn't end it
  until it is.
- It ends only when a text it knew is gone or changed, or the store was restored. A
  piece that is cut out of a note within about a second of its writing can escape it.
- It keeps the store open a second time for this, which costs as much memory again.
- It doesn't go with `--listen-outside`, which you confirm at a terminal at each start.

## What stays open

- Whoever has a credential can read the whole store, other projects too, until
  you revoke it.
- Eight addresses of the tailnet can take all 64 connections without a
  credential. Others are turned away then; nothing is lost or read.
- Over IPv6 the 8 connections are counted for a whole /64 network. Tailscale's own
  IPv6 addresses may all be in one, and then one agent can take the place of the
  others. Listen on the tailnet's IPv4 address (`100.…`), where each counts alone.
- On a Mac `moult serve` and the hooks over HTTP don't work yet and say so. SSH
  works there, and so do the tools over HTTP, whose connection the agent's own
  program makes.
