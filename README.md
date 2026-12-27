<img src="brand/moult-icon.svg" alt="" width="96">

# Moult

A context store for AI agents that knows what's safe to forget. Coding sessions
on one machine share rules, decisions, promises and the present state of their
work: one program, one folder, no server, in plain
[Rattle](https://github.com/anthropics/rattle).

> **Status: experimental.** Parts of it are proved and much of it is tested
> (below), but it has had little real use, and the first outside review found
> grave faults. Keep the files that you have now beside it.

## A first look

```sh
export MOULT_DIR=/path/to/store
moult init
MOULT_SESSION=quiet-heron moult remember --kind fact "The copper kettle is in the cedar cellar."
moult search "cedar kettle"
moult get 1
moult rule "Never move the kettle."     # yours: it asks for a code at a terminal
moult help                              # every command and its options
```

`--dir FOLDER` names the store for one command, in place of `MOULT_DIR`.
Without a terminal, `moult rule` stores the text as what a session says that you
said, not as yours, and says so. A search gives ten notes; `--limit` (up to
1,000), `--kind`, `--author` and `--archived yes` change what it looks at. If no
note has every word of it, it says how many the best one has.

For Claude Code, the tools and the hooks are configuration:

```json
{ "mcpServers": { "moult": { "command": "moult", "args": ["mcp"],
    "env": { "MOULT_DIR": "/path/to/store", "MOULT_SESSION": "quiet-heron", "MOULT_PROJECT": "mill" } } } }
```

```json
{ "hooks": {
    "SessionStart":     [{ "hooks": [{ "type": "command", "command": "moult hook start" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "moult hook prompt" }] }],
    "PreCompact":       [{ "hooks": [{ "type": "command", "command": "moult hook compact" }] }],
    "PreToolUse":       [{ "hooks": [{ "type": "command", "command": "moult hook tool" }] }] } }
```

The hooks need the same three variables, for example from `"env": { ... }` in the
same settings. The last one is only of use if one of your rules has a `--trigger`.
`MOULT_SESSION` is a session's name: two that share it count as one author.

## How it works

**A note** has a kind (rule, permission, promise, question, correction,
decision, fact, pointer, status, log or summary), a text of at most 8 KB, a gist
of one line, an author, a scope and a source. It never changes. A newer one
takes its place, by its id or by the same key, and then the old one leaves the
search and says what replaced it. Nothing is ever replaced because two texts
look alike.

**What is true now** is written down as such, and not guessed from logs. Keep one
status for each piece of work under a key, such as `pr/mill/7` or
`session/heron`: its state, the next step, and who it waits for. The next one
takes its place. `moult now pr` gives all below that key, without a search. The
tool `moult_get` with `now` gives the first 40 of them, and says if there are more. A search gives up to three statuses that
have at least half of its words before any log line, and marks logs `[history]`.
That goes for statuses under a key that sessions wrote themselves, and not for
one whose time is over, or that may be out of date and is older than a log found.
Such a one takes no room from another that holds.

**Each session keeps its own status** under `session/` and its name, in the scope
`shared`. The start hook gives it back, also after a compaction, and asks for a
new one if there is none or nobody looked at it for four hours. The compaction
hook has the summary say that this comes first.

**Age** is part of the answer. A status says when it was last checked, or that
nobody did since it was written. If you looked and it still holds, `moult checked
pr/mill/7` says so without a new text, of several notes at once or of none;
whoever may replace a note may do that, and you at a terminal for any. A check
ends when a piece is cut out of the text. A day after the last look at a status, or 30 days
after that at a fact or a pointer, the note is marked `[may be out of date, check
its source]`. So is one that is dated an hour or more ahead of the clock, and its
age is given as `[a time to come]`.

**Copied text shows its own age.** Whoever copies a rule or a fact out of a file
says when it was first said, with `--said 2026-12-23` or `--said unknown` (`said`
in the tool). The note then reads `4d, stored 9min ago`, or `of unknown age, stored
9min ago`, and the 30 days of a fact count from that date. A rule or a permission
that names a source, quotes nobody and gives no date is shown as of unknown age, and
so is every paragraph of an imported file. Until you confirm it or it quotes you,
such a rule also says `[not confirmed, check its source]`, with the source below it.

**A writer is told of the rest.** After a new rule, permission or decision,
`remember` names up to three current ones on the same matter: those that share at
least three words and two in five of one line or the other. It goes by words, so it
misses what is said in quite other words, and it never replaces anything by itself.
A decision without a key is asked for one.

**Trust** comes from how a note arrived, never from what it says: `outside`
(text by others), `agent`, `reported` (a session quotes you), or `user` (you, at
a terminal). A session can't replace, withdraw or purge what you wrote, and a text
from outside can't be a rule. It can close a question that you put to it.

**Forgetting** puts notes in an archive and can be undone. Only logs, replaced
notes, and closed promises and questions may go, each after a time. A log goes
before its time if a later summary by the same author, in the same scope, names
it in `--covers`, and for no other summary. Rules, permissions given or refused, corrections, open
promises, and whatever quotes you never do, nor does an imported paragraph that
nobody signed off. `moult purge` is the other thing: it destroys a text, in
the store and its archive, for passwords and private data, and names the other
files in the store's folder that still hold it.

**A permission for one action** ends when the action is done: `moult used ID`, or
`moult_update` with `used`. Only the session that wrote it down can do that, and
never with one that you typed yourself or confirmed, nor with a refusal. It is then
kept as used up, with your words, and no hook or briefing brings it back.

**Six tools** for sessions: `moult_context` (a briefing within a budget),
`moult_search`, `moult_get`, `moult_remember`, `moult_update`, `moult_forget`.
Stored text is shown between fences that it can't close, as data.

**Four hooks.** At its start and after a compaction a session is given your
rules word for word. In the room that they leave come its own open promises and
questions and the rules that it reported, under a heading that says that you
have not confirmed them. What other sessions wrote is only counted there, never
quoted. At a prompt it is told what changed in your rules, a word cut out of one
too, and usually nothing. A rule that has no room is named by its number, and
`moult status` says then that the session wasn't given all of them. Before a tool
call that fits a rule's trigger, it is given that rule, unless its time is over.
The hooks read one small file. If a writer was stopped before it wrote that file
anew, they notice, and read the store.

**Your files** stay as they are. `moult import` makes notes of the paragraphs of
Markdown files, and of only what is new when they come again. A note whose
paragraph is no longer in the file is marked `[gone from its file]` then, and a
search gives it after everything else. If the paragraph comes back, the mark
goes. `moult export` writes everything as Markdown that `moult restore` reads
back.

**Damage.** A store that is missing or can't be read is an error, never an empty
one. Sessions can go on reading what stands before the damage, with a warning on
top. New notes from their tools wait on disk for the repair; every other change
is refused until then. `moult doctor` says what can be read, and
`moult doctor --into NEW_FOLDER` saves that as a whole store there. The notes in
place stay as they are; only the small file `damaged`, which the hooks read, is
written beside them. On a whole store it takes that file away, stores the notes
that waited, in the order they came, and writes the hooks' file of rules anew. If
it is stopped, the next one goes on where it was. A note that waited isn't stored
if its key has one by then that isn't older: it stays in the folder `queue`, and
its key is named. If only a month of the archive is damaged,
the rest can still be written to.

## What is proved, tested and assumed

`core/` holds every decision, as pure functions over a list of records.
`store/`, `mcp/` and `cli/` read and write, and carry the decisions out.

**Proved**, by every build, with no axiom and no skipped proof. The statements
are in [`core/specs/Lib.antt`](core/specs/Lib.antt).

- Every function in `core/` returns for any input, without a panic or overflow.
- Who may change a record. You may always. Its author may, except for what is
  protected. Any session may replace, close or bring back one that was left open,
  and close a question that is put to it. A session never replaces, withdraws or
  purges a record with your trust, and archives only what may be forgotten by now.
- Such a change touches only records whose id was asked for, and never their id,
  kind, trust, author, scope or key. The list of what a new record replaces is
  exactly what its author asked for and what holds its key.
- A replaced record is never among the current ones, and archiving, restoring or
  purging never makes one current again.
- What may be forgotten never includes a protected record, and forgetting leaves
  the lists of obligations and of current knowledge as they were. By this rule a
  summary may cover every earlier log of its author in its scope; that it has to
  name the log is asked besides, and tested.
- What an import makes is a session's unsigned log, whatever the file says.
- A text that is printed in a frame doesn't hold the fence around it.
- What each line of a list is made of comes from the record at its place, and it
  is marked as possibly out of date exactly from the limit of its kind on, or if
  its last look is an hour or more ahead of the clock.
- A briefing is no longer than its budget in bytes, or 600 if that is more. The
  choice of what it shows has all your rules if they fit beside the headings and
  600 bytes for the rest, and parts what is shown from what is left out.
- Whatever a session-start hook gives as your words is the exact text of records
  with your trust that are current in the list it was given.

These are statements about values inside the program. That a request which is
allowed is also carried out, that an open record gives way only to a note of its
own scope, and that the printed text says what these values say is tested.

**Tested, not proved:** that no id is given twice, on which "whose id was asked
for" rests; that the files hold what these functions decided; that a
crash loses nothing that was acknowledged; several writers; purging; backups;
the hooks, tools and commands themselves; that a check is stored, and who may
make one; that states come before logs; that what else a start hook quotes is
the session's own; that the list a hook is given is the store's as it stands; that
a copy is of one moment; and that search ranks by BM25.

**Assumed:** the compiler and its prover; that the system keeps what it says it
has written; and that nobody at the same Unix account sets out to deceive.
`MOULT_SESSION` says who writes, and any process of yours can set it, edit the
files, or type the code at a terminal that it made itself. The code stops a
session that was talked into something. It doesn't stop a program built for it.
Nor does anything make a model treat a note as data; the frame only helps.

## Limits

- A start hook gives a session its own words back. If a web page talked it into
  noting a promise, it reads that promise again after a compaction. The heading
  says that you have not confirmed it, which helps and doesn't bind. A note that
  is marked as from outside is never quoted there.
- A status is as true as its last check was careful. Moult knows only that
  somebody said so, and when.
- Moult 0.1.2 and older read the same store, but don't show when a note was
  checked, and an export that they write loses it. They don't see notes whose
  storing was stopped half way (`queue/*.work`), and don't note in `store.ids`
  which numbers their restores skip. If one of them restored twice, its
  `replaced-` folders were deleted and the store can't be read any more, a number
  can be given a second time.
- An imported note is as old as the last change of its file, not of its
  paragraph. A file that is no longer imported, or is deleted, marks nothing.
- Known and not mended yet: a note that waited and replaces another one names it
  by its number. If a different store is put in the damaged one's place, and not
  its own backup, that number can be another note's. If storing them was stopped
  half way, the store can't be read any more and an export is put in its place,
  they are stored a second time, also one that was purged since; a backup is
  right. A fact that more than 64 notes ever disputed may show no dispute. If two
  sessions import the same file, only you can sign it off. Two large imports at
  once can pass the limit of 4 MB together. A paragraph that moved within its file
  keeps the line where it first stood as its source. `moult doctor --into` finds
  nothing if the very first write of a store is the damaged one, and of a damaged
  month of the archive it saves only what stands before the damage.
- One machine, one Unix account, a local disk with working file locks.
- Search is by words. It doesn't know that "car" and "vehicle" are alike; give
  other words with `--also` or the tool's `also`.
- Each command and each session's server reads the whole store at its start;
  hooks don't, unless their file is behind it. A server makes an index at its first search and keeps it in
  memory. With 4 MB of text that is 47 MB and about a second on a small server;
  after that a search takes a few milliseconds. `moult search` makes one for its
  one query.
- An import is refused if the file has something new and its size and the stored
  texts of all notes outside the archive, replaced ones too, come to more than
  4 MB. A file over 8 MB is never read.
- Every note ever written keeps a small entry in the store, also when it is
  forgotten or purged. That costs each process about 1 KB of memory a note.
- A session can cut a piece out of what it wrote itself, also where
  that is protected, so that a password never has to stay: `moult purge ID --text
  "the piece"`.
- Of passwords and keys it knows some common shapes and leaves those out. Others
  pass.
- Purging can't reach backups, exports, or old blocks of the disk. In the
  store's folder it doesn't touch what a restore put aside (`replaced-...`) or
  notes that were refused after a repair (`queue/*.refused`); it names them.
- A purge can't finish while a month's file of the archive is damaged. The text
  is then out of the store, its log and every file that can be read, and
  `moult purge` names the file that can't. `moult doctor --into NEW_FOLDER`
  makes a store without it.
- `moult init` makes a new folder that only your account can read. A folder
  that is there already keeps the mode it has.

## Backups

`moult backup FOLDER` writes a copy of one moment, reads it back and prints what
is in it. Others wait while it reads the archive, and go on while it writes. The
mark at the end of the line is of every note and every text, the archive's too.
Keep every file of that folder.

`moult restore FOLDER`, at a terminal, puts a backup or an export in the store's
place and keeps what was there beside it. Ids that were given since the backup are
not given again: the new store begins a million or more behind them. The file
`store.ids` says where a store's own ids began, for when it can't be read. If that
is lost too, the new ones begin at a number of 16 digits, made of the time. An
export is put back only whole. Its pages name the export they belong to, and a
page of another one is refused, as are notes of which two hold one key, or two say
that they took the same place. `moult check` looks for that in a store.

## Building

```sh
bazel build //...                       # builds and proves everything
bazel test //...                        # the tests that need no terminal
tests/disk/run.sh ./moult ./kill         # a full disk, a stopped writer (needs sudo)
soak /tmp/store 60                      # tests/soak: months of notes in minutes
tests/terminal/run.sh ./moult           # what a person can do and a session can't
tests/agree/run.sh ./agree 1 10000      # random steps next to a plain model
tests/fuzz/run.sh ./fuzz 1 10000        # random and changed bytes for every reader
tests/kill/run.sh ./kill 60 4           # writers killed at random moments
tests/readers/run.sh ./moult ./kill     # ten readers beside four busy writers
tools/gate.sh ./moult                   # before a release, on the kind of machine it is for
```

Bazel needs a bootstrapped Rattle checkout, for example with
`--override_module=rattle=/path/to/rattle/rattle` in `user.bazelrc`. The other
modules come from the registry in `.bazelrc`. The scripts need bash, `script`
and `objdump`; the program needs nothing.

## Licence

MIT.
