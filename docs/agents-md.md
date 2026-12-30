# AGENTS.md: rules for agents without Moult

Many programs read a file `AGENTS.md` in a project's folder. Moult can write rules and
decisions of yours into it, so that an agent without Moult knows them too. **Nothing goes
in by itself:** you mark each one at a terminal, with a code.

```sh
moult rule "Keep the sluice notes in metric."   # say it is #7
moult agents-md --mark 7                        # it gets a new number, say #8
moult agents-md                                 # what would change; writes nothing
moult agents-md --write                         # writes it
moult agents-md --check                         # exit 1 if the file is out of date
moult agents-md --unmark 8                      # the rule stays, but not for the file
```

**That file is often public.** Read what you mark as if it stood on a web page.

## What goes in

- Only rules and decisions of your own that hold now and that you marked: those of this
  project, and those for every project. A marked rule for every project goes into the
  file of each project where you use `--write`.
- Never a note of a session, a status, a note of another project, or one that was
  replaced, withdrawn or purged. No session and no import can mark anything.
- A text that looks like a password or a key is refused. So is one that wouldn't stand
  in the file as what it is: with a line that begins with `#`, a code block, a comment, an HTML
  tag at the front of a line, an end tag or a tag such as `<h2>` or `<img>` anywhere but
  between backticks, the definition of a link, or a character that can't be seen. Moult names the note
  then and writes nothing, not the others either. What an older Moult wrote stays in the
  file until the next write; then such a text is refused, and you unmark or reword it.
- Links, images and `@path` inside a line stay as you wrote them. Some programs load a
  file that is named by `@path`.

A session can dispute a marked rule, but that doesn't take it out: your rule holds until
you end it. If you replace the rule or cut a word out of it, the new text isn't marked.
If you put a backup or an export in the store's place, its marks come with it, and
Moult lists them before you type the code.

If two projects of one name were told apart, a rule from before stands in the files of
both. Once you end its mark or replace it, it leaves both files, also where the old rule
still holds. For the other project, store it again with its `--scope` and mark that.

If a marked rule ends, it leaves the file with the next `--write`.
`--check` in your project's checks tells you when that is due. It needs your store, so it
belongs on your machine, such as in a hook of git, and not on a server without your notes.

## What happens to the file

Moult writes one block, between two lines of its own:

```
<!-- moult:begin (written by moult agents-md; edit outside of it) -->
<!-- moult:end -->
```

Outside of the block not a byte changes. If one of the two lines is missing, or stands
there twice, Moult writes nothing and says so. What you write inside the block yourself is
gone with the next `--write`. If nothing is marked any more, the block goes.

`moult agents-md FILE` takes another file, and gives it the notes of the project that the
file is in, wherever you are and whatever `MOULT_PROJECT` says; only `--project NAME`
goes before the folder. If you joined two projects, it gets those of both. Links aren't followed, and a file over 1 MB, one of another user or one with
a second name (a hard link) isn't written. If the store is damaged, or notes are missing
from it, nothing is written either: what is missing may have ended a mark.

**A purge doesn't reach the file.** What was written stands there until the next
`--write`, and in the history of git for good. The same goes for every copy that somebody
made.

## Reading the file

```sh
moult agents-md --read
```

shows your rules, the lines outside of the block with their numbers, and which of
them read the same or nearly the same as a line of a rule. It stores nothing. The file is somebody's
text and not your word, so it can't replace a rule of yours or allow anything.

Moult compares the words of single lines, without a model. **It doesn't find every
contradiction:** two lines that say opposite things in different words look unrelated to
it, and it misses a sentence that is broken into several lines.

## Older versions

Moult 0.5.0 and older read the same store and pass over the mark. If you replace a marked
rule with an old one, the mark is gone.
