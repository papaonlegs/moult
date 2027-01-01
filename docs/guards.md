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

## Examples

Write the rule first, then give the guard its number. Each of these catches the usual
way and misses others, so look at the last column before you count on one.

| guard | catches | runs without a word |
|---|---|---|
| `--command "git push"` | `git push --force`, `git -C mill push` | `gh pr merge 5`, `sh deploy.sh` |
| `--command "terraform destroy"` | `terraform -chdir=x destroy` | `terraform apply -destroy`, `make destroy` |
| `--path infra/prod` | `rm -rf infra/prod`, `cd infra/prod && terraform apply` | `rm -rf infra`, `terraform apply` |
| `--command rm` | `rm -rf build`, `rm -fr build`, `rm notes.txt` | `find build -delete`, `git clean -fd` |
| `--command "DELETE FROM"` | `psql -c 'DELETE FROM customers'` | `psql -c 'delete from customers'`, `psql -c 'TRUNCATE customers'`, `psql -f clean.sql` |

Capitals count, so for SQL make a second guard in small letters. With `--command "rm -rf"`
only that spelling is caught, not `rm -fr`. For data that must not go, a guard isn't
enough: give the agent an account for the database that can't delete, and keep a backup.

## What each program can do

| | asks you | stops the step |
|---|---|---|
| Claude Code | yes; with nobody there, the step is refused | yes |
| Codex | no: the step is stopped, and the agent told to ask you | yes |
| Qwen Code, Kimi Code, Mistral Vibe | no, as Codex | yes |
| Goose, with `moult hook tool --as goose` | no, as Codex | yes |
| others with a hook of `moult hook tool`, or one without `--as` | no, as Codex | if it takes Claude Code's answer |
| programs without a hook before a tool call | no | no: the rule comes at the start as before |

Tried in real sessions on 29 December 2026, with Claude Code 2.1.358 and Codex 0.179.0.
Not tried: Codex without its sandbox, and Codex's subagents.

**In Cline, Kilo Code, OpenClaw and Pi a guard stops nothing: the step runs, and nobody
is asked** (seen on 30 December 2026 with Cline 3.0.77, Kilo Code 7.11.3, OpenClaw
2026.12.23 and Pi 1.12.0). The same holds for Goose with Moult 0.6.0 and older.

In Goose 1.64.0 a guard was tried with a stand-in for the model. `moult setup goose`
writes the hook into `~/.agents/plugins/moult/hooks/hooks.json`. If Goose is to stop the
step too when the hook crashes or is too slow, put `"on_failure": "block"` beside the
command there:

```json
{ "hooks": { "PreToolUse": [{ "hooks": [{ "type": "command",
  "command": "moult hook tool --as goose", "on_failure": "block" }] }] } }
```

Then a Moult that is gone or broken stops every step, so take the hook out before you
remove Moult. Goose gives the agent no reminders and doesn't say when Moult couldn't
look; `--strict` stops the step then.

With the same stand-in a guard stopped the step in four more, each with a hook before a
tool call that was written by hand: Qwen Code 0.34.0 with `moult hook tool --as claude`,
Crush 1.2.1 and Mistral Vibe 3.2.9 with `--as plugin`, Kimi Code 2.11.1 with `--as kimi`.
For Qwen Code, Kimi Code and Mistral Vibe `moult setup` writes that hook now. For Qwen Code it says `--as
qwen`, so that a question becomes a stop.

In Codex, after your yes, run the step yourself or end the guard for that time: an
agent that tries again is stopped again. Codex has to trust the hook once (`/hooks`).

From another machine it works the same over SSH, but links there aren't followed, and
Moult isn't told whose folder `~` is there: give the path without it, like `--path .ssh`.
Over HTTP it is only a reminder, because a program never obeys what a server
elsewhere answers.

**If the agent's machine can't reach Moult, nothing is stopped there, with `--strict`
too:** that machine doesn't know your guards. The session is told that this step was not
checked and to ask you first.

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
  A path with a pattern or a variable in it, such as `infra/pro*` or `infra/$ENV`, isn't
  filled in. If it may lead there, the session is told that the step couldn't be checked
  whole, and `--strict` stops it. That goes for `rm .env*` and `rm .env$X` too. These
  run without a word: a `*` alone, as in `rm -rf *` in the folder above, `.*`, a choice
  in brackets, as in `infra/@(prod|x)`, and a choice in quotes that the program itself
  fills in, as in `rg -g 'infra/{prod,x}/**'`.
  A pattern in quotes counts as well, because `git` and `find` fill it in themselves. So
  a strict guard on `prod` also stops `grep -r "pro*" src`. Braces in quotes are left as
  they are, but not after `eval`; so are those in a script given to Python or Node.
- `--tool "mcp__mail__*"`: a tool by its name, or by how it begins.

**It doesn't see a command on a folder above.** With `--path infra/prod`, `rm -rf infra`
runs without a question and takes `infra/prod` with it. If that matters, guard the folder
above too, or the command: `--command "rm -rf"`.

It doesn't see an alias, another variable than `$HOME`, what a script does that is run,
`rm -r -f` for `rm -rf`, or what is typed into a shell that is open already.

## If Moult can't look

The step goes on and the session is told that nobody was asked. With `--strict` it is
stopped. For that a folder lies beside the store, `store.guards`, from the first
guard on. Only your account can read it, if the drive keeps Linux rights; `moult doctor` says so
if others can.
It has the patterns and numbers of the guards, not your rules' words, and
the times at which they acted, not the commands. If you renamed the project, only guards
under its present name are known then.

If the store's list of projects is damaged or gone, nobody can tell whose guards are
meant. Then the guards of every project hold in every folder, and the session is told
why. `moult doctor` says how to mend it.

The check ends by itself after about ten seconds at the most, and the session is told that
it wasn't done. `--strict` stops the step then too, by the list in that folder. **If the
disk with that folder doesn't answer at all, the step runs, with `--strict` too.** If a check was cut off half way, the next one tells the session. A step with more than 200
different paths, or with quotes in quotes more than four deep, may not be checked
whole; that is told too. A hook that never started leaves no trace, so nobody can tell
of that. `moult doctor` tries each guard with a made-up call.

## Who can change one

Only you, with a code at a terminal. A guard is part of your rule: a session can't
make, widen, loosen or end one, an import can't bring one, and a session's doubt about
the rule changes nothing. If you end or replace the rule, or its time is over, the guard
ends; Moult says so before the code. `moult guard` also names a guard whose project no
folder has any more, such as after a new list of projects.
A purge of a word that stands in the guard ends the guard too, and the rule stays.

If the store loses a rule that had a guard, by damage or because an older copy was put
back, the step runs, but the session is told that you had a guard on it. That stays so
until you end it: `moult guard` lists it as LOST, and `moult guard ID --off` at a terminal
ends the reminder. A Moult from 0.5.0 to 0.6.0 that still runs, such as the tool server
of a session from before the upgrade, ends it with its next note: start such sessions
anew after an upgrade.

Moult 0.4.8 and older read the same store and only remind of such a rule. If one of them
writes to it, such as one that a session started before you upgraded, the guards still
hold for the hooks of the new one. If you replace the rule with an old one, the guard is
gone. A purge by an old one doesn't look for the word in guards.
