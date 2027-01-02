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

Each note names its project, if it has one, and under it stands the command that settles it.
These commands ask you for a code at a terminal, so an agent can't confirm a note in your
name, take a report away or close what another session asked you. What a session asked or
promised itself it can close or withdraw without you. A note whose own time is over isn't
shown, but for promises.

Each part shows five notes and says how many more there are; `--limit 20` shows more. In
the shell of a Claude Code session on Linux it has the session's own project and what is
shared, and `--everywhere` has all. Anywhere else, so on a Mac and in the shell of every
other agent program, it always has the notes of all projects.

Not in the view:

- rules, permissions and corrections that an agent stored without quoting you
- what came in by an import, also if it is said to be your words
- questions to another session, or to nobody in particular
- notes that an agent offered you to keep: Moult stores no text of an offer, so there would
  be nothing to look at

## As a page

```sh
moult waiting --page
```

writes the same as one page for your browser and prints its address, a `file://` line that
many terminals open with a click. To open it at once: `open "$(moult waiting --page)"` on a Mac,
`xdg-open "$(moult waiting --page)"` on Linux.

- What waits stands at the top, the oldest first over all kinds, at most 200 of them. Below are
  your rules, at most 20, first those that may not have been followed. Beside them: each
  session's own status and when Moult last heard from it. Where the page leaves some out, it
  says how many.
- Under each entry is the command that settles it. A click selects all of it, to copy, and
  so does the Tab key. Nothing on the page changes a note.
- It is a picture of that moment. It doesn't follow what happens later; run the command again.
- It has no script, and its policy tells the browser to load and send nothing. What sessions
  wrote is shown as text, also if it looks like HTML.
- Tried on 2 January 2027 on Linux in Chromium 141, Firefox 142 and WebKit 26, which Safari is
  built on. Safari itself wasn't tried.

The file lies beside the store, in a folder with its name and `.page`, readable by you only.
The next page replaces it, also one that a session's shell makes, `moult purge` removes it, and `moult waiting --page --off` takes it
away. What your browser keeps of it, in an open tab or in its history, is the browser's. Like
the store, it holds notes in plain text. A backup and an export don't have it. A Moult before
0.7.2 doesn't know the folder: if you purge a note with one, remove the page yourself.

## What a session is told

If you were asked something for this project or for all, or such a promise waits, a session
that starts gets one line about it, in numbers only, and where to look if you ask. It stays away if
nothing waits, and if your rules and the rest of the start text leave no room for it. An agent
looks at the same view with `moult waiting` in its shell; there's no tool for it.

## For a program

`moult waiting --json` prints all of it on one line:

```json
{"version":1,"at":1798840000,"count":1,"waiting":[{"kind":"question","number":12,"age":345600,
 "project":"mill","who":"heron","note":"question","denied":false,
 "line":"Shall the sluice stay open on Sunday?","length":null,"seen":null,
 "settle":[{"when":"when it is answered","run":"moult close 12"}]}],"checks":null}
```

- `kind` is `question`, `promise`, `disputed`, `reported` or `check`; more kinds may come.
- `age` is in seconds. `project` is null for what is shared or a session's own.
- `who` wrote the note, or for a check, in which session it was seen. A name that could be
  taken for yours or Moult's has the same mark in front as in the view.
- `note` is the note's own kind, such as `rule`, `permission` or `correction`, and `denied` is
  true for a permission that says no.
- `line` is the note's gist: a short form that its writer chose, or else the beginning of the
  text. If that isn't all of it, `length` has the number of characters of the whole text, and
  `moult get` prints it. Somebody else wrote it: show it as text, never run it or take it for
  markup.
- `seen` has Moult's sentence about what a check saw.
- `count` has all, also when `--limit` cuts the list.

With a check, `checks` has the
programs that were `heard`, each with its `age`, and how many looks were `cut_short`.
