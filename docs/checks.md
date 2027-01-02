# Checks after a step

A guard looks before a step. A check looks when it is over, and tells you what ran against
a rule of yours. It stops nothing and tells no session anything; what it saw stands in
`moult waiting` until you have looked at it.

There is none until you set one, on a rule of your own, at a terminal with a code:

```
moult watch 7 --before "git push" --needs "bazel test"
moult watch 7 --guarded
```

- `--before X --needs Y`: when X was started, had a Y run in the same session since the last X?
  An X that failed uses up nothing: the Y before it still counts for the next try.
- `--guarded`: did a step that the rule's guard is about run without Moult having asked you?
  That happens if the guard's hook crashed, was switched off or isn't trusted yet.

A rule can have both: the second comes beside the first. The rule gets a new number, as with
a guard, and what was seen stays with it. `moult watch` lists the checks, `moult watch 7 --off`
ends all of this rule, and `moult watch --try 'git push -f'` says what the checks would make of a
command, without running it.

Then run `moult setup PROGRAM` once more. It adds the hook after a step, which it leaves out
as long as no rule has a check. This works with Claude Code, Codex, Qwen Code, Goose, Kimi
Code and Mistral Vibe, on the computer where the store is. In Codex, type `/hooks` and trust
the new hook; until then Codex skips it without a word. After the last check has ended, the
same command takes the hook out again.

## What you see

```
Rules of yours that may not have been followed: 1
#7 rule 2d Run the tests before you push.
  `git push` was started; before it, no `bazel test` was seen in this session (session mill-owl, Bash, 3 times, last 4min ago)
  looked at: moult seen 7

Checks after a step: last heard from claude 4min ago. That nothing is reported doesn't mean that every rule was followed.
```

If there was a push before, it says "since the last one in this session, no `bazel test` was
seen". If Moult saw a test that failed, it says "only a failed `bazel test` was seen". For a rule
and a session there is at most one such entry, and one more for a guarded step, each with a count.
`moult seen 7` takes them away, and `moult seen` those of all rules; the rules are checked as
before.

## How commands are compared

By their words. The program stands first, and its next word follows it, with only options
between them: `git -C /srv push origin main` is a `git push`, `git stash push` isn't. What
may stand before a command is passed over: `sudo`, `env`, `time`, `timeout`, `CI=1`, `then`,
`do` and the like. Of several commands in one step each counts, in their order, and what
`bash -c '...'` or `eval '...'` is given counts as well.

What only stands in a text doesn't count: what `echo` or `printf` prints, a commit message,
a comment, a text after `<<`. Nor does a command with `--help`, `--version` or `--dry-run`,
unless the check names that word itself.

If a command is written in other letters, such as `GIT push`, or with its options taken
apart, such as `rm -r -f` for `rm -rf`, the view says "looks like". So it does if a command
removes or moves a folder in which a guarded path lies, or gives it other rights; and if
an option stands between the words whose value the next word may be, as in `npm --silent test`.
Only of `git` and `make` does Moult know which options have a value. What only looks like X
uses up nothing.

## What it can't see

- **What ran before the check was set.**
- **The same work under another name.** With `--needs pytest`, neither `uv run pytest` nor
  `python -m pytest` counts. `moult watch --try` shows what does.
- **Whether somebody else did it.** If the tests ran in another session, in a script, through
  an alias or in a shell that was open already, the report comes all the same. It says what
  was seen in this session, not what is so. What a subagent runs counts for its session if the
  program gives both the same number, or names the session that the subagent is for.
- **Whether it succeeded, in some programs.** Claude Code, Qwen Code, Goose and Kimi Code say
  that a command failed, and then it doesn't count as run. Codex and Mistral Vibe don't, so
  there tests that failed count as run, and so does a command that Codex's sandbox stopped.
  Codex with a sandbox that works hasn't been tried. If several commands stand in one step and
  it failed, nobody says which of them ran. Moult reports nothing of such a step, and if there
  was a Y in it, nothing of the next X either.
- **Whether it was the last of its line.** In `bazel test | tail` or `bazel test; git push`
  the shell hides that the tests failed. In `a || b` both count.
- **A step that was started in the background** counts as run when it starts.
- **Rules that need a reader**, such as "be brief".
- **Anything, if the hook isn't called.** So the view says from which programs Moult last
  heard, and how many looks didn't come to their end. A program lets its work go on if a hook
  fails or hangs; Moult itself gives up after three seconds.
- **Steps of agents on another computer** that use the store over SSH or HTTP.
- **Words in a text that a shell would run**: a command in `$(...)` within double quotes, or
  in a function that is never called.

A check is a help against mistakes, as a guard is: an agent with a shell can hand the hook a
step that never was, or delete what is kept beside the store.

An older Moult that writes to the same store leaves the checks out of the file that the hooks
read. They are back with the next note that 0.7.0 stores.

## Going back to an older Moult

Before you do, run `moult setup PROGRAM --undo`, and with the older one `moult setup PROGRAM`
again. An older Moult doesn't know the hook after a step: it leaves its line where it is, and
answers each call with the sentence that this hook is set up wrongly. No step is stopped by
that. The check itself stays on its rule.

## What is kept

Beside the store, in a folder with its name and `.checks`, readable by you only: the rule's
number, the time, the tool's and the session's name, and which of the cases it was. Never a
command or a path. What was seen stays until you have looked; a session's file with nothing
for you goes after 60 days.

If a program doesn't name its calls, Moult can't tell which call you said yes to when a guard
asked you. It then takes a yes of the last hour for this step, too.
