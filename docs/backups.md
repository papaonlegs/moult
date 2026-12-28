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

Keep the `replaced-...` folder that a restore names until you have looked at the
notes that came back.

`moult backup FOLDER` writes a copy of one moment, reads it back and prints what
is in it. Others wait while it reads the archive, and go on while it writes. The
mark at the end of the line is of every note and every text, the archive's too.
Keep every file of that folder.

`moult restore FOLDER`, at a terminal, puts a backup or an export in the store's
place and keeps what was there in a folder `replaced-...`, whose name it says. Ids that were given since the backup are
not given again: the new store begins a million or more behind them. The file
`store.ids` says where a store's own ids began, for when it can't be read. If that
is lost too, the new ones begin at a number of 16 digits, made of the time. An
export is put back only whole. Its pages name the export they belong to, and a
page of another one is refused, as are notes of which two hold one key, or two say
that they took the same place. `moult check` looks for that in a store.
