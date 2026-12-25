<img src="brand/moult-icon.svg" alt="" width="96">

# Moult

A context store for AI agents that knows what's safe to forget. Coding sessions
on one machine share rules, decisions, promises and the present state of their
work: one program, one folder, no server, in plain
[Rattle](https://github.com/anthropics/rattle).

> **Status: experimental.** Parts of it are proved and much of it is tested
> (below), but it has had no outside review and little real use. Keep the files
> that you have now beside it.

## A first look

```sh
export MOULT_DIR=/path/to/store
moult init
MOULT_SESSION=quiet-heron moult remember --kind fact "The copper kettle is in the cedar cellar."
moult search "cedar kettle"
moult get 1
moult rule "Never move the kettle."     # yours: it asks for a code at a terminal
moult help                              # every command
```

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

**Trust** comes from how a note arrived, never from what it says: `outside`
(text by others), `agent`, `reported` (a session quotes you), or `user` (you, at
a terminal). A session can't replace, withdraw or purge what you wrote, and a text
from outside can't be a rule. It can close a question that you put to it.

**Forgetting** puts notes in an archive and can be undone. Only logs, replaced
notes, closed promises and questions, and notes that a summary covers may go,
each after a time. Rules, permissions given or refused, corrections, open
promises, and whatever quotes you never do, nor does an imported paragraph that
nobody signed off. `moult purge` is the other thing: it destroys a text, in
the store and its archive, for passwords and private data, and names the other
files in the store's folder that still hold it.

**Six tools** for sessions: `moult_context` (a briefing within a budget),
`moult_search`, `moult_get`, `moult_remember`, `moult_update`, `moult_forget`.
Stored text is shown between fences that it can't close, as data.

**Four hooks.** At its start and after a compaction a session is given your
rules word for word. At a prompt it is told what changed in them, and usually
nothing. Before a tool call that fits a rule's trigger, it is given that rule.
What sessions report is only ever counted there, never quoted.

**Your files** stay as they are. `moult import` makes notes of the paragraphs of
Markdown files, and of only what is new when they come again. `moult export`
writes everything as Markdown that `moult restore` reads back.

**Damage.** A store that is missing or can't be read is an error, never an empty
one. Sessions can go on reading what stands before the damage, with a warning on
top. New notes from their tools wait on disk for the repair; every other change
is refused until then. `moult doctor` saves what can be read into a new folder,
and changes nothing in place.

## Search by meaning, if you want it

Search goes by words. With a small language model beside the store it also finds
notes that say the same in other words:

```sh
moult meaning install model.safetensors vocab.txt   # the files of bge-micro-v2
moult meaning update                                # the numbers of every note
moult meaning remove                                # by words only again
```

**It may not be worth it.** On our 40 exam questions no model joined with word
search beat word search alone. On the 60 questions that we tuned it on, all twelve
models that we tried helped. So it is optional, and nothing depends on it.

- The first four places are always the first four by words. After them the two
  lists take turns, and a note that only meaning found is marked `[by meaning]`.
- `--words`, or `"words":true` in the tool, asks for words alone. So does an id, a
  phrase in quotes, and a search in the archive. Hooks never use the model.
- The briefing of `moult_context` marks such notes too, and has three at most.
- Each search reads the model (18 MB) and gives the memory back. While it has it,
  it also makes the numbers of up to eight notes that have none.
- The numbers are in `meaning/`, in the store's folder. They tell something of
  what a text was about, so a purge takes them out before it says that it is
  done. Backups and exports leave the folder out.
- Beside each note's numbers is a mark of the text that they were made from.
  Numbers whose mark doesn't fit the note's text are never used. The next search
  that uses the model takes them out of the file, unless another process has the
  numbers just then, and so does `moult meaning update`. A search with `--words`,
  for an id, for a phrase in quotes or in the archive doesn't. While the model is
  damaged they stay, unused, until it is installed again and one of the two has
  run, or until `moult meaning remove`.
- **Before you install a model, replace every `moult` program from before 0.2.0
  that can reach the store, and restart the sessions and servers that run.** An
  older one, also one that is started later, opens the store as before, because
  the store's format is the same. It doesn't know of the numbers, so it finishes a
  purge without taking them out of `meaning/`. The mark keeps them from being
  used, but they are in the file until they are taken out as above.
- `moult status` has two counts, each of how many times a note was shown to an
  agent and how many times the agent then read it with `moult_get`. The first is
  of notes that share no word with the query. The second is of notes that stood
  among the first five results and wouldn't by words alone: judge the model by
  this one, because most notes that meaning brings to the front do share a word.
  Each server counts a note once, so one that two sessions were shown counts twice.
- Of texts by others, at most every fifth note that meaning finds is one.
- A model or numbers that are damaged cost one line of notice; the words answer.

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
  kind, trust, author, scope or key. A new record replaces exactly what its author
  asked for and what holds its key.
- A replaced record is never among the current ones, and archiving, restoring or
  purging never makes one current again.
- What may be forgotten never includes a protected record, and forgetting leaves
  the lists of obligations and of current knowledge as they were.
- What an import makes is a session's unsigned log, whatever the file says.
- A text that is printed in a frame doesn't hold the fence around it.
- Each line of a list is made of the record at its place.
- A briefing keeps to its budget. If your rules fit in it beside the headings and
  600 bytes for the rest, all are shown; whatever isn't is counted as left out.
- Of the list by words and the list by meaning, joined: each id comes from one of
  them, none comes twice, it starts with the first four by words, and with an empty
  list by meaning it is the list by words.
- The only words of records that a session-start hook prints are the exact texts
  of current records with your trust.

**Tested, not proved:** that no id is given twice, on which "whose id was asked
for" rests; that the files hold what these functions decided; that a crash loses
nothing that was acknowledged; several writers; purging; backups; search by
meaning, with a tiny made-up model; the hooks, tools and commands themselves; and
that search ranks by BM25.

**Assumed:** the compiler and its prover; that the system keeps what it says it
has written; and that nobody at the same Unix account sets out to deceive.
`MOULT_SESSION` says who writes, and any process of yours can set it, edit the
files, or type the code at a terminal that it made itself. The code stops a
session that was talked into something. It doesn't stop a program built for it.
Nor does anything make a model treat a note as data; the frame only helps.

## Limits

- One machine, one Unix account, a local disk with working file locks.
- Search by words doesn't know that "car" and "vehicle" are alike; give other
  words with `--also` or the tool's `also`, or see search by meaning.
- Each process reads the whole store at its start and keeps an index in memory.
  With 4 MB of text that is 47 MB and about a second on a small server; after
  that a search takes a few milliseconds. Imports stop at 4 MB in reach.
- Every note ever written keeps a small entry in the store, also when it is
  forgotten or purged. That costs each process about 1 KB of memory a note.
- A session can cut a piece out of what it wrote itself (`moult purge ID --text`),
  also where that is protected, so that a password never has to stay.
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

`moult backup FOLDER` writes a consistent copy while others go on, reads it back
and prints what is in it. Keep every file of that folder, the archive too.
`moult restore FOLDER`, at a terminal, puts a backup or an export in the store's
place and keeps what was there beside it. Ids that were given since the backup
are not given again.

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
