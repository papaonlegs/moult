# How Moult works

What a note is, what counts as true now, who may change what, and what is ever
forgotten. What it can't do is in [limits.md](limits.md).

The store is a binary log in one folder. Leave its files untouched and use
`moult search` to find notes. `moult export FOLDER` writes Markdown pages that
you can read or search with `grep`. `moult import FILE.md` brings Markdown in
as source logs. To bring back a complete export with its note metadata, use
`moult restore FOLDER`.

**By hand.** `moult help` lists every command, `moult help COMMAND` explains one.
`--dir FOLDER` names the store for one command; else it is the folder in
`MOULT_DIR`, or `~/.local/share/moult/store`. `moult rule`, `allow` and `deny` ask
you to type a code at a terminal. Without a terminal they store the text as what a
session says that you said, not as yours, and say so. A search gives ten notes;
`--limit` (up to 1,000), `--kind`, `--author` and `--archived` change what it looks
at. If no note has every word of it, it says how many the best one has.

`moult feedback [feature|bug] TEXT...` prints a draft with your text, Moult
version and system, and a GitHub link where you can send it yourself.

**A note** has a kind (rule, permission, promise, question, correction,
decision, fact, pointer, status, log or summary), a text of at most 8 KB, a gist
of one line, an author, a scope and a source. It never changes. A newer one
takes its place, by its id or by the same key, and then the old one leaves the
search and says what replaced it. Nothing is ever replaced because two texts
look alike. If a search has words that only such an older note had, it names the
note that took its place, and the older one's number, so that you can read both
with `moult get` and see whether the one is really the newer word on the other.

Lists and searches show the gist. If a rule, a permission or a correction says more
than that, they say so: `[first 120 of 260 characters]`, or `[gist; the text has 260
characters]` if somebody wrote the gist. `moult get ID`, or the tool `moult_get`, has
the whole text.

**What is true now** is written down as such, and not guessed from logs. Keep one
status for each piece of work under a key, such as `pr/mill/7` or
`session/heron`: its state, the next step, and who it waits for. The next one by
the same author takes its place. `moult now pr` gives all below that key, without a search. The
tool `moult_get` with `now` gives the first 40 of them, and says if there are more. A search gives up to three statuses that
have at least half of its words before any log line, and marks logs `[history]`.
That goes for statuses under a key that sessions wrote themselves, and not for
one whose time is over, or that may be out of date and is older than a log found.
Such a one takes no room from another that holds.

**To hand work from one agent to another**, store its status as open, so that the
other may replace it, and both use the same key:

```sh
moult remember --kind status --key pr/mill/7 --open yes "Tests pass. Next: codex-mill reviews it."
```

With the tool that is `open: true`. Without it only its author can go on with that
key, and another gets a refusal.

**To correct a note of your own**, look up its number and name it:
`moult remember --kind correction --replaces 12 "The kettle is in the shed."` Of
another's note a session can only say that it is wrong (`--disputes 12`). If a search
finds both, the one that disputes comes directly before the disputed one, also in a short
list that would have ended before it. Other hits may move back a place for that. Your own
words never do, nor does a rule, permission or correction that quotes you. Nothing moves
if the disputed note is one of those or from a more trusted source, if the one that
disputes it is a log or its time is over, or if its paragraph is gone from its file. What
you said yourself
you end with `moult retire 12`. `moult list --disputed` shows every note that another
one says is wrong, the oldest first.

**A dispute never weakens what you said.** Your rule, permission, refusal or
correction is then marked `[holds; questioned by #14, which is for the user to
decide]`, and the other sessions are told that it still holds and that you should
hear of the question. It ends when you change it, or when the time you gave it is
over. Look at the note with `moult get 14`; if it is wrong, `moult retire 14` takes
it and the mark away. A refusal, rule or correction that a session took down in your words, and
you didn't confirm, is marked `[quotes the user; questioned by #14; not confirmed: keep to
it where it forbids, don't rely on it where it lets you do something, and ask the user]`.
A permission of that kind isn't to be relied on at all until you decide.

**Each session keeps its own status** under `session/` and its name, in the scope
`shared`. The start hook gives it back, also after a compaction, and asks for a
new one if there is none or nobody looked at it for four hours. The compaction
hook has the summary say that this comes first.
Only the session writes there, and below its name, as in `session/heron/plan`.
Another one can if the note that stands there is open, and what it writes there is
open too. If a note of another session stands at a session's own status, its own
takes that place, and the old one is kept as replaced. One that quotes you gives way
only to one that quotes you too. You can write there at a terminal with a code, and
what you wrote stays until you `moult retire` it. Under a new name a session can't
go on with its old status, and none can write one for a session that has ended. In
the other scopes these keys are like any other. This prevents mix-ups. It is no
protection against a session that means harm, as a session is free to choose its
name.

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
files in the store's folder that still hold it. `moult purge ID` takes the whole
text, `moult purge ID --text -` a piece of it, read from the input, so that it isn't
in your shell's history. Backups, exports and the programs' own records of a
conversation are yours to clean.

Run `moult forgetting` to see the periods, or `moult forget` to see them with
the notes that may go. The defaults are 7 days for logs, 2 days after a status is
replaced, 30 days after a decision, fact or pointer is replaced, and 14 days
after a promise or question is closed. At a terminal, try

```sh
moult forgetting --logs 14 --statuses 2 --lore 60 --closed 14
```

Each value can be 1 to 3650 days or `never`. Omitted options keep their current
values. A summary that names a log still lets it go early, even with
`--logs never`. `moult forgetting --usual` resets all four periods. Both changes
ask you to type a confirmation code at the terminal.

The settings are a shared rule of yours under `moult/forgetting`, visible via
`moult list` and `moult get`. Hooks skip it when showing or counting rules.
Moult 0.3.1 skips the settings part when opening the store and uses its own
fixed periods again.

**A permission for one action** ends when the action is done: `moult used ID`, or
`moult_update` with `used`. Only the session that wrote it down can do that, and
never with one that you typed yourself or confirmed, nor with a refusal. It is then
kept as used up, with your words, and no hook or briefing brings it back.

**Six tools** for sessions: `moult_context` (a briefing within a budget),
`moult_search`, `moult_get`, `moult_remember`, `moult_update`, `moult_forget`.
The briefing gives a session that never looked before, as far as there is room, the
notes that fit its task, the ten newest that you wrote, the newest summary, the ten
newest states, all that is open and ten other notes, however old they are. What came
from outside stands behind what sessions wrote here. It says how many it leaves out.
Your rules, permissions and corrections and what the session owes come first, then what
was reported in its project. The rules and permissions that other sessions reported for
all may take half of what is left, those that fit the task first. Then come news and
hits: your other notes and those of its project before others.
Later it gives what is new since then. If open promises or questions don't
fit, it names the oldest of them. `moult_search` with an empty `query` and
`"kinds":["promise","question"]` lists all that are open, oldest first. To see what
one session still owes, use its name: `moult list --open --author NAME`. What is open
for you: `moult list --open --to user`; `moult status` says how many questions that are.
Stored text is shown between fences that it can't close, as data. One call of
`moult_remember` stores up to 20 notes, the further ones in `more`; one that is
refused doesn't keep the others out, and the answer names it. Only if the first
isn't in the right form, such as a kind that doesn't exist, is none of them stored. If
none is refused, none was stored just before and no two are the same, they are written
in one step: after a power cut all of them are there, or none.

**Suggested notes.** If you turn it on, an agent may offer you a note to keep: seldom,
the same not again within 90 days, and never after a skip. [How that works](suggestions.md).

**Four hooks.** At its start and after a compaction a session is given your
rules word for word. In the room that they leave come the rules and refusals that it
reported itself and then its own open promises and questions, under a heading that
says that you have not confirmed them. Then one line names up to twelve notes of its
project, such as facts and decisions: its own with the key you see in a list, those of
other sessions by number alone. What other sessions wrote is only counted there, never
quoted. At a prompt it is told what changed in your rules, a word cut out of one
too, and usually nothing. A rule that has no room is named by its number, and
`moult status` says then that the session wasn't given all of them. Before a tool
call that fits a rule's trigger, it is given that rule, unless its time is over; a
rule with a [guard](guards.md) can have you asked first or stop the step.
How far that goes differs from program to program, and with Hermes a change is told to one
conversation only: [what each can do](harnesses.md#what-each-one-can-do), [limits](limits.md).
The hooks read one small file; a start reads the store too, for that line. If a writer was stopped before it wrote that file
anew, they notice, and read the store.

**Your files** stay as they are. `moult import` makes notes of the paragraphs of
Markdown files, and of only what is new when they come again. A note whose
paragraph is no longer in the file is marked `[gone from its file]` then, and a
search gives it after everything else. If the paragraph comes back, the mark
goes. Files of one name in two projects or folders are told apart for that; Moult keeps a
checksum of where each lies. Copies of a repository with one address count as one place. If a
folder is renamed or the address changes, notes from before aren't marked any more. Notes
that came by a Moult before 0.6.1 or by a restored export have no place yet: a file of the
same name elsewhere that shares a paragraph with them can mark them, until their own file
is imported again. The text that you bring has to be the file's own of that moment: if the file
changed, or another process brought it meanwhile, the import is refused and can be
run again. An empty file is an error too, and changes none of its earlier notes.
`moult export` writes everything as Markdown that `moult restore` reads
back.

**For agents without Moult** you can mark rules and decisions that `moult agents-md`
writes into a project's [AGENTS.md](agents-md.md).

**From and for another program.** `moult import FILE.json` also takes a file in the
format `artificial-persona.memory.v1`, and first only shows what would come in and
what wouldn't, how many are new, and how many from before are no longer in the file;
`--apply yes` stores it and prints the same list. A list of such notes without the
name of the format is taken too. Such notes are text from outside that nobody
has signed off, whatever the file says of them: never your word, never a rule or a
permission. They replace nothing: a key from there becomes a word to search for. If
you bring a newer file of the same name, only what changed comes in, and a note that
is no longer in the file is marked. So is one that has expired there since, or that
Moult would refuse now. A note whose end can't be read comes in without one, and is
counted. `moult export --format
artificial-persona.memory.v1 FILE.json` writes the shared facts, decisions and
statuses that hold into one new file. It lists what stays out, such as your rules, and
what gets lost, such as whose word a note is. The format was read from that
program's open local edition; its hosted service wasn't tried.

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
the rest can still be written to, until somebody purges a note: that purge can't be
finished then, and every other change is refused until the store is saved with
`moult doctor --into`.
