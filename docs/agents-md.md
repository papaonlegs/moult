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
- A text that looks like a password or a key is refused, and so is one that would break
  the file. Moult names the note then and writes nothing.

If a marked rule ends or you replace it, it leaves the file with the next `--write`.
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
gone with the next `--write`.

**A purge doesn't reach the file.** What was written stands there until the next
`--write`, and in the history of git for good. The same goes for every copy that somebody
made.

## Reading the file

```sh
moult agents-md --read
```

shows the lines outside of the block with their numbers, beside your rules, and which of
them read the same or nearly the same as a rule. It stores nothing. The file is somebody's
text and not your word, so it can't replace a rule of yours or allow anything.

Moult compares words, without a model. **It doesn't find every contradiction:** two lines
that say opposite things in different words look unrelated to it.

## Older versions

Moult 0.5.0 and older read the same store and pass over the mark. If you replace a marked
rule with an old one, the mark is gone.
