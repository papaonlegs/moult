# Updating Moult

If Moult came with Homebrew, `brew upgrade moult` is the way. Otherwise:

```sh
moult update
```

prints one line for your computer. It fetches the newest release and hands it to Moult:

```sh
curl -fsSL https://github.com/papaonlegs/moult/releases/latest/download/moult-linux-x86_64.tar.gz | moult update
```

A release file that you already have works too: `moult update FILE`.

Moult then

1. checks that the file came whole, that it is a release of Moult for this computer, and
   that it is newer than the one you have;
2. shows what it will do and asks for a code, at your terminal;
3. writes a copy of your notes beside the store, in a folder with its name and `.before`;
4. puts the new program in the place of the old one, in one step, and keeps the old one
   beside it.

If anything fails before that step, nothing has changed. `moult update --back` exchanges
the two programs again. Your notes stay as they are, both ways.

Sessions that are running keep the program they were started with. Start them again when
it suits you; the two versions work on one store meanwhile.

**What it doesn't protect you from.** "Whole" means that nothing was lost or changed by
accident on the way. Who made the file, Moult can't tell: as with the install line, that
rests on GitHub and on your connection. Somebody who has taken over the GitHub account
could publish a false release, and Moult would take it. There is no signature yet. To
compare a download by hand: the release's `SHA256SUMS` has the sum beside the same file's
name with the version. Moult
starts no other program, so it doesn't try the new one out either.

- **Moult never looks for a new version by itself**, and it tells nobody which one you have.
- **No session can start it.** It asks for a code at a terminal, and no tool, hook or text
  for agents names it. As everywhere in Moult, that stops a mistake, and not a program
  that sets out to act as a person at a terminal.
- **There is one copy of the notes and one old program.** The next update replaces both.
  `moult purge` takes the copy away, because it would still hold the text. To keep a copy
  for longer, use `moult backup` ([backups](backups.md)). A Moult older than 0.7.3 doesn't
  know that copy: if you purge a note with one, remove the folder yourself.
- On a Mac Moult can't see where a link leads. If the `moult` you call is a link, it says so
  and changes nothing: call the program itself by its whole path.
- It needs to write to the folder of the program. It never asks for other rights; where
  you can't write, it says so and stops.
