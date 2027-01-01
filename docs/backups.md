# Backups

The live store is a binary log in one folder. Leave the files untouched. Use
`moult search` on the store, or `moult export FOLDER` to write Markdown pages
you can read and search with `grep`. `moult import FILE.md` brings Markdown in
as source logs. Use `moult restore FOLDER` to bring back a whole export with
its note metadata.

```sh
moult backup ~/moult-2026-12-28       # a folder that isn't there yet
moult restore ~/moult-2026-12-28      # at a terminal; asks first
```

Going back to Moult 0.3.1 loses no note. But that version doesn't tell projects
of one name apart: the second one, which 0.4.0 calls `mill-2`, is `mill` again
there. It doesn't see the notes and rules of `mill-2`, and what it writes meanwhile
belongs to `mill` after the next upgrade.

Keep the `replaced-...` folder that a restore names until you have looked at the
notes that came back.

`moult backup FOLDER` writes a copy of one moment, reads it back and prints what
is in it. Others wait while it reads the archive, and go on while it writes. The
mark at the end of the line is of every note and every text, the archive's too.
Keep every file of that folder. A backup that was stopped before it was done is refused
by `moult restore`; make a new one in another folder.

`moult restore FOLDER`, at a terminal, puts a backup or an export in the store's
place and keeps what was there in a folder `replaced-...`, whose name it says. Ids that were given since the backup are
not given again: the new store begins a million or more behind them. Before you type
the code it shows which of your own rules, permissions, refusals and guards the folder
brings that don't hold now, which ones go, and what changes in the list of projects.
What you were shown is what is put in place, also if the folder changes meanwhile.
`moult restore --show FOLDER` only lists it. **Read that list:** a backup or an export is
only as trustworthy as the place where it lay, and whoever could write there could put
words of theirs among yours. The file
`store.ids` says where a store's own ids began, for when it can't be read. If that
is lost too, the new ones begin at a number of 16 digits, made of the time. An
export is put back only whole. Its pages name the export they belong to, and a
page of another one is refused, as are notes of which two hold one key, or two say
that they took the same place. `moult check` looks for that in a store.

If something other than Moult cuts the file `store.log`, or puts an older one in its
place, the notes stored since are gone, and what is left reads like a whole store.
Moult writes down how long that file was, so `moult doctor`, `moult check` and `moult
status` say that notes are missing, until a backup is put back or you delete the file
`store.cut`. Sessions are told too, at their start and before the next prompt, and get
no permissions meanwhile, because one may have been taken back in what is gone. `moult backup` and `moult export` still write their copy then, but say it
too and fail, so that a nightly backup doesn't pass for a whole one. The copy that
`backup` makes is marked as well, also once it is put back; an export can't be. It can't see that if `rules.at` or the whole folder was put back with it,
or if a Moult older than this one wrote first.

**After such a cut a number can be given twice.** The next note gets the number that the
first lost note had. If a file, a commit or another session names a number from the
missing time, it may now mean another note. Putting a backup back avoids that, because a
restore goes on far above.
