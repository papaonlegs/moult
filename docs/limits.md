# Limits

What Moult doesn't do, and what is known to be wrong with it.

- A guard is no lock. If its hook crashes or is too slow, Claude Code runs the step
  and tells nobody. [More on guards](guards.md)
- What `moult agents-md` wrote into a file stays there until its next `--write`, and in
  the history of git for good. A purge reaches neither. Its `--read` compares words, so
  it misses most contradictions. [More on AGENTS.md](agents-md.md)
- With [suggested notes](suggestions.md) turned on, whether an agent offers something, asks
  Moult first and passes on your skip is up to the model. Marks of an offer's words stay in the store's
  folder, and whoever has it can test a guess against them. A purge doesn't reach them;
  `moult suggestions clear` does.
- A briefing shows only some of what other sessions reported for all in full when there is
  much of it, and names the rest by number, those that fit the task first. To have a
  reported rule always shown, confirm it: `moult confirm ID`.
- A purge reaches texts, not names: a password in a note's key, scope or addressee
  stays in the store. `moult purge` says so.
- Of a very long query only the first 256 words or so are looked for.
- A session chooses its own name. If it can be taken for the user's or Moult's, such as
  `User`, Moult says before the note that it is by a session. It knows capitals, spaces,
  signs and many letters that look alike, but not all there are. Only what is marked
  `user` is yours.
- Before you agree to something, Moult shows a long text in parts for a window of 80
  columns and 24 rows. It doesn't ask how large yours is: in a smaller one the beginning
  of a part can scroll away, so scroll up before you type the code.
- A start hook gives a session its own words back. If a web page talked it into
  noting a promise, it reads that promise again after a compaction. The heading
  says that you have not confirmed it, which helps and doesn't bind. A note that
  is marked as from outside is never quoted there.
- A status is as true as its last check was careful. Moult knows only that
  somebody said so, and when.
- Moult 0.1.3 and older read the same store, but don't show how old a copied text
  is. An export that they write, or a piece that they cut out of a note, loses it.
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
  right. If two
  sessions import the same file, or two of one name, each can sign off only the notes that
  it brought itself; you can sign off all. Two large imports at
  once can pass the limit of 4 MB together. A paragraph that moved within its file
  keeps the line where it first stood as its source. `moult doctor --into` finds
  nothing if the very first write of a store is the damaged one, and of a damaged
  month of the archive it saves only what stands before the damage.
- A hook and server without a verified shared identity use one name for the
  program and project. These sessions share an author and status. If a remote
  credential has that name too, its agent can replace what they stored under a key;
  `moult remote add` warns if the name is in the store already.
- An identified session can continue an earlier run's work under the same name.
  Withdrawal, purge, import sign-off and use of a permission belong to the run
  that wrote the note.
- A program running as your Unix user can set `MOULT_PROJECT`. Use a confirmed
  folder choice to keep a project selection for that folder.
- The store belongs to one Unix account on a local disk with working file
  locks. Remote credentials can read the whole store. Whoever has an agent's
  host has its SSH key or its credential for HTTP. [SSH](remote.md), [HTTP](http.md)
- A write that finds the store in use waits for up to ten seconds and then says that it
  is busy; nothing of it is stored then. That happens if a program that is just writing
  is stopped and not ended, with Ctrl-Z for example.
- `moult serve` has no encryption of its own. It doesn't run on a Mac yet, nor do
  the hooks over HTTP there; both say so. It keeps the store in
  memory between tool calls and first catches up with what others wrote. The first
  call, and the first after every five minutes, reads all of it:
  about 0.1 seconds at 1,000 made-up notes and 0.4 at 5,000 (3.6 MB of text), on a
  small server with two processors. The others took 1 to 2 milliseconds for a
  search and 10 to 16 for a new note. The server then took 37 MB at most at 5,000 notes.
  A call that finds the store in use waits a quarter of a second at most, and then
  reads it for itself. So calls that come at once while the store is still being
  read, at the start, after five minutes or while another program holds it, each
  read all of it: eight searches on a server just started took 2.4 seconds together
  and 171 MB at 5,000 notes, 0.13 seconds and 16 MB at 1,000. The hooks read the
  store anew each time.
- Hermes doesn't say in which project a session works. Moult gives it your rules and
  refusals of every project, each with the project's name, and the agent has to tell which are
  meant. What you allow in one project only isn't shown there, and notes kept for one
  project may not be found. `moult setup hermes --project NAME` ends all that for a
  Hermes with one project. All its conversations count as one reader of notes: that a
  note has changed, or that a session questions a rule of yours, is told to the one that
  asks next and not to each. What one of them changes itself isn't news to the others
  either. A new or changed rule reaches each.
  [More](harnesses.md#what-each-one-can-do)
- On a Mac Moult can't tell which running Claude Code it belongs to. After `/clear`
  the session still counts as the one from before: it isn't told that an earlier
  conversation wrote a note, and can withdraw or purge it, sign off its import and
  use up a permission that it reported. A `moult` command that the agent runs in its
  shell signs as `terminal`, not with the session's name. The tools
  sign with the right name.
- Over HTTP nothing proves to an agent that the server is yours: whoever answers
  at its address gets the credential and can tell the agent anything, though not
  allow or change a command.
- `moult project use` holds for conversations that begin after it. One that is open
  or that you resume keeps its project.
- Search is by words. It doesn't know that "car" and "vehicle" are alike. Whoever
  stores a note can give other words to find it by (`--also`, the tool's `also`); a
  search can't, so try it again with another word.
- In a large store, a question that shares only names with its note finds it less
  often. With made-up notes, the right one was among the first ten for 87 of 120
  such questions at 5,000 notes, and for 114 at 300. Asked in the note's words, or
  with some of them, it was there for 116 or more of 120 at every size up to 5,000.
  Many logs that repeat the words of a question make it worse: with those, a
  question in other words mostly failed from 1,000 notes on. Other ways to rank
  were tried and didn't clearly help.
- In Chinese, Japanese, Korean, Thai, Lao, Khmer and Burmese text each two neighbouring
  characters count as a word, because telling the words apart would take a dictionary.
  So a word is found inside a sentence, and now and then a pair is found that spans two
  words. Such text takes longer: with 4 MB of it, made up of random Japanese words, the
  first search after a start took about 2 seconds, and `moult_context` for a task of 500
  characters about half a second each time. The server needed 53 MB at most.
- Each command and each session's server reads the whole store at its start;
  hooks don't, unless their file is behind it, but for the one at a session's start. With
  1,400 notes that start took about 0.02 seconds longer on a small server, and with 20,000
  short ones, three quarters of them the project's own, up to half a second. A server makes an index at its first search and keeps it in
  memory. With 4 MB of text that is 47 MB and about a second on a small server;
  after that a search takes a few milliseconds. `moult serve` keeps it with the store; callers that
  each read the store for themselves need the memory each time. `moult search` makes one for its
  one query.
- The larger the store, the longer it takes to store a note, as each is compared with those
  much like it. Measured once in January 2027 on a small server (2 processors, 4 GB), with
  made-up notes, 20 in each call of `moult_remember`: an empty store took 10,000 notes in 19
  seconds, 30,000 in a good 2 minutes and 100,000 in 22 minutes. At 10,000 notes a search
  then took about 2 milliseconds and Moult 32 MB of memory, at 30,000 about 8 and 126 MB, at
  100,000 about 13 and 324 MB.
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
- Purging can't reach backups, exports, or old blocks of the disk. The copy that `moult
  update` makes it does reach, and takes it away. In the
  store's folder it doesn't touch what a restore put aside (`replaced-...`) or
  notes that were refused after a repair (`queue/*.refused`); it names them.
- After a purge or a restore, `moult serve` lets go of the old text and writes over
  the memory it freed, also when nobody calls. **Nothing guarantees that no copy stays
  in the memory of a server that keeps running, until it ends.** It would be shown to
  nobody, but whoever may read the server's memory could find it. To be sure, start the
  server again after a purge. What the clearing doesn't reach: free pieces between
  others that are in use, and up to 3,584 bytes at the end of some large pages of
  memory. If the system has no more memory to give, the clearing stops early. What
  the system wrote to its swap space is out of reach too. A session's own `moult` may
  have the text in its memory until it ends.
- How often a copy stayed was measured on 29 December 2026, on GitHub's machines with
  the processors kept busy and nobody calling. With the clearing of 0.4.7, none of 880
  purges and restores in 220 fresh servers had a copy after 8 seconds, and none of 1,760
  in 4 servers with 440 each. With 0.4.6, 4 of 1,420 in 355 fresh servers had one after
  8 seconds and none after 35. Of 16 servers of 0.4.6 with about 440 each, one kept a
  copy after 21 of 107 plain purges, because its clearing kept missing the same few
  places, one kept a copy once, and 14 kept none for longer than 35 seconds. Four
  servers are few: don't take these numbers as a promise.
- A purge can't finish while a month's file of the archive is damaged. The text
  is then out of the store, its log and every file that can be read, and
  `moult purge` names the file that can't. `moult doctor --into NEW_FOLDER`
  makes a store without it.
- `moult init` makes a new folder that only your account can read, unless the drive
  keeps no Linux rights, such as a drive of Windows. A folder that is there already
  keeps the mode it has. `moult init` and `moult doctor` say so if others have a right
  to the folder.

## In WSL

On 30 December 2026 we tried Moult 0.6.3 in WSL 3.0.5 with Ubuntu 24.04, with made-up
notes, on one of GitHub's machines.

- **It works** with the store on the disk of the Linux system: two sessions that write
  at once, the question for the code in a classic console window, `moult setup`, and the
  hooks of Goose 1.64.0 with a stand-in for the model.
- **Keep the store off `/mnt/c`.** Notes work there, but the drive takes the order to
  close a folder and doesn't do it: other accounts of that Linux system may be able to read
  the store. Whether you can type a code with a store there wasn't tried.
- **Not tried:** the app Windows Terminal, an agent program that runs in Windows itself,
  other agent programs, and a session with a real model.
