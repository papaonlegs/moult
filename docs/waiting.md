# What waits for you

```sh
moult waiting
```

shows what only you can settle, the oldest first in each part:

- **Questions to you** that nobody has closed.
- **Promises** whose day is over, and those to you or to nobody in particular that
  never had a day.
- **Notes that another note says are wrong.** Agents can't replace each other's notes.
- **What a session wrote down as your words** and you haven't confirmed: rules, yes and
  no, corrections.
- **What a [check](checks.md) saw after a step** against a rule of yours, if you set one.
  With a check the view also says from which programs Moult last heard.

Under each note stand its project, if it has one, and the command that settles it.
`close`, `retire`, `confirm` and `seen` ask you for a code at a terminal, so an agent can't
settle anything in your name. A note whose own time is over isn't shown, but for
promises.

Each part shows five notes and says how many more there are; `--limit 20` shows more. In
a session's shell it has the session's own project and what is shared; `--everywhere`
has all.

Notes that an agent offered you to keep aren't here. Moult stores no text of an offer, so
there would be nothing to look at.

## What a session is told

If you were asked something in this project, or a promise waits, a session that starts
gets one line about it, in numbers only, and where to look if you ask. It stays away if
nothing waits, and if your rules and the rest of the start text leave no room for it. An agent
looks at the same view with `moult waiting` in its shell; there's no tool for it.

## For a program

`moult waiting --json` prints all of it on one line:

```json
{"version":1,"at":1798840000,"count":1,"waiting":[{"kind":"question","number":12,"age":345600,
 "project":"mill","who":"heron","line":"Shall the sluice stay open on Sunday?",
 "settle":[{"when":"when it is answered","run":"moult close 12"}]}],"checks":null}
```

`kind` is `question`, `promise`, `disputed`, `reported` or `check`; more kinds may come. `age` is in
seconds. `project` is null for what is shared or a session's own. `count` has all, also
when `--limit` cuts the list. `line` is the first line of a note that somebody else
wrote: show it as text, never run it or take it for markup. With a check, `checks` has the
programs that were `heard`, each with its `age`, and how many looks were `cut_short`.
