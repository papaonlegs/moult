# Guards: a rule that can stop a step

**A guard helps against mistakes and is no lock.** An agent with a shell can write
a script or take another program. And if the hook crashes, is too slow for the
program or isn't trusted there, the program runs the step and tells nobody. Codex
can't ask you: there the step is stopped. Don't rely on a guard for anything that must
not happen.

Nothing is guarded until you say so, rule by rule, at a terminal:

```sh
moult rule "Ask me before you flash the sluice."   # say it is #7
moult guard 7 --command "sluice flash"             # it gets a new number, say #8
moult guard --try "cd gate && ./sluice flash -a"   # what would happen; runs nothing
moult guard                                        # the guards, and how often each acted
moult guard 8 --off                                # the rule stays, its guard ends
```

When an agent is about to run `sluice flash`, its program asks you first, with your
rule as the reason. With `--stop` the step is stopped instead.

## What each program can do

| | asks you | stops the step |
|---|---|---|
| Claude Code | yes; with nobody there, the step is refused | yes |
| Codex | no: the step is stopped, and the agent told to ask you | yes |
| others with a hook of `moult hook tool`, or one without `--as` | no, as Codex | if it takes Claude Code's answer |
| programs without a hook before a tool call | no | no: the rule comes at the start as before |

Tried in real sessions on 29 December 2026, with Claude Code 2.1.358 and Codex 0.179.0.
Not tried: Codex without its sandbox, and Codex's subagents.

**In Goose, Pi and OpenClaw a guard stops nothing: the step runs, and nobody is asked**
(seen on 30 December 2026 with Goose 1.64.0, Pi 1.12.0 and OpenClaw 2026.12.23).

In Codex, after your yes, run the step yourself or end the guard for that time: an
agent that tries again is stopped again. Codex has to trust the hook once (`/hooks`).

From another machine it works the same over SSH, but links there aren't followed, and
Moult isn't told whose folder `~` is there: give the path without it, like `--path .ssh`.
Over HTTP it is only a reminder, because a program never obeys what a server
elsewhere answers.

## What it catches

Plain matching, no model. If you give more than one, all have to fit.

- `--command "sluice flash"`: these words in this order in one plain command;
  others may stand between them, so `sluice --dry flash` is caught, and `git push`
  also catches `git stash push`. Capitals count. The first word fits a program with
  its folder too, an option fits with `=value`. Commands behind `&&`, `;` and `|`,
  in brackets, in quotes and in `bash -c "…"` are looked at one by one, so a text
  in quotes that reads like the command is caught as well.
- `--path infra/prod`: this file or folder and all below it, wherever it stands; from
  the root if it begins with `/`. It catches the tools that change files, patches,
  and commands that name the path: also as the program that is run, behind `>`, with
  `~` or `$HOME` in front, and after `cd`, `pushd` or `git -C`. Tools that only read go
  on, unless `--tool` names one; a command that reads the path is caught, because Moult
  can't tell. `..` and links are followed; on a Mac only links to folders, not to a file.
- `--tool "mcp__mail__*"`: a tool by its name, or by how it begins.

**It doesn't see a command on a folder above.** With `--path infra/prod`, `rm -rf infra`
and `rm -rf infra/*` run without a question and take `infra/prod` with them. If that
matters, guard the folder above too, or the command: `--command "rm -rf"`.

It doesn't see an alias, another variable than `$HOME`, what a script does that is run,
`rm -r -f` for `rm -rf`, or what is typed into a shell that is open already.

## If Moult can't look

The step goes on and the session is told that nobody was asked. With `--strict` it is
stopped. For that a folder lies beside the store, `store.guards`, from the first
guard on. It has the patterns and numbers of the guards, not your rules' words, and
the times at which they acted, not the commands. If you renamed the project, only guards
under its present name are known then.

The check ends by itself after about ten seconds at the most, and the session is told that
it wasn't done. `--strict` stops the step then too, by the list in that folder. **If the
disk with that folder doesn't answer at all, the step runs, with `--strict` too.** If a check was cut off half way, the next one tells the session. A step with more than 200
different paths, or with quotes in quotes more than four deep, may not be checked
whole; that is told too. A hook that never started leaves no trace, so nobody can tell
of that. `moult doctor` tries each guard with a made-up call.

## Who can change one

Only you, with a code at a terminal. A guard is part of your rule: a session can't
make, widen, loosen or end one, an import can't bring one, and a session's doubt about
the rule changes nothing. If you end the rule, or its time is over, the guard ends.
A purge of a word that stands in the guard ends the guard too, and the rule stays.

Moult 0.4.8 and older read the same store and only remind of such a rule. If one of them
writes to it, such as one that a session started before you upgraded, the guards still
hold for the hooks of the new one. If you replace the rule with an old one, the guard is
gone. A purge by an old one doesn't look for the word in guards.
