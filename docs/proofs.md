# What is proved, tested and assumed

`core/` holds every decision, as pure functions over a list of records.
`store/`, `mcp/` and `cli/` read and write, and carry the decisions out.

**Proved**, by every build, with no axiom and no skipped proof. The statements
stand at the functions in [`core/src`](../core/src), in the terms of
[`core/specs/Lib.antt`](../core/specs/Lib.antt).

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
  the lists of obligations and of current knowledge as they were. The planner,
  plan execution and individual archive check are proved for any `Stays` values.
  A plan changes only the location of an eligible record whose id it names.
  The CLI accepts 1 to 3650 days or `never`, and Moult 0.3.1 uses its fixed
  periods when reading the same store. By the core rule a
  summary may cover every earlier log of its author in its scope; that it has to
  name the log is asked besides, and tested.
- The last step before `moult serve` lets a request go on is given three answers: whether
  it comes from where it may, whether it passes the check of its `Host` and `Origin`, and
  the valid credential that was found for it, if one was. It lets in that credential, and
  only if the first two are yes. How the three are found out is tested. Reading
  the request and that check are proved in `exo_http_rt`; its connections,
  threads and time limits aren't.
- What an import of a file makes is a session's unsigned log, whatever the file says. What
  comes from another program's store is unsigned too and marked as written outside; it is
  a fact, a decision or a status, as it says there, and never a rule or a permission.
- A text that is printed in a frame doesn't hold the fence around it.
- What each line of a list is made of comes from the record at its place, and it
  is marked as possibly out of date exactly from the limit of its kind on, or if
  its last look is an hour or more ahead of the clock.
- A briefing is no longer than its budget in bytes, or 600 if that is more. The
  choice of what it shows has all your rules if they fit beside the headings and
  600 bytes for the rest, and parts what is shown from what is left out.
- Whatever a session-start hook gives as your words is the exact text of records
  with your trust that are current in the list it was given.
- Only a rule that you write yourself can have a guard, and what a hook acts on is
  the guard of a record with your trust that is current. With the lines above: no
  session makes, changes or ends one. The proof is about records as they are read. If
  an older Moult left the guards out of the file that the hook reads, they come from the
  list beside the store; that this list says what the store says is tested, not proved.

- Only a rule or a decision that you write yourself, here and not in a file that was
  brought in, can be marked for AGENTS.md, and what is given out for that file is the
  text of a record with that mark and your trust that is current.
- The block in AGENTS.md changes nothing outside of itself: the new file is the old
  one's bytes before a place, the block, and the old one's bytes from a later place on.
  That the two places are those of Moult's own lines is tested, not proved, and so is
  that each project's file gets only its own notes.

These are statements about values inside the program. That a request which is
allowed is also carried out, that an open record gives way only to a note of its
own scope, and that the printed text says what these values say is tested. So is the one
exception to who may replace a record: a session's own status, `session/` and its name in
the scope `shared`, takes the place of a note that another session left there. For that
step the rule is given this one note as open. It never holds for a note with your trust,
and the rule about trust stays: a note that quotes you gives way only to one that does
so too.

The proofs say that no session can end or replace what you said. They say nothing of
the words in which a session hears of another's doubt: that those never tell it to
leave your rule is tested, for the hooks, `moult_context`, `moult_get` and
`moult_search`.

**Tested, not proved:** that no id is given twice, on which "whose id was asked
for" rests; that the files hold what these functions decided; that a
crash loses nothing that was acknowledged; several writers; purging; backups;
the hooks, tools and commands themselves; how often an agent may offer a note; that a session is shown only notes that are
in its reach; that a check is stored, and who may
make one; what a guard catches and what a program is told then; that states come before logs; that what else a start hook quotes, keys of notes too, is
the session's own; that the list a hook is given is the store's as it stands; that
a copy is of one moment; and that search ranks by BM25.

**Assumed:** the compiler and its prover; that the system keeps what it says it
has written; and that nobody at the same Unix account sets out to deceive.
`MOULT_SESSION` says who writes, and any process of yours can set it, edit the
files, or type the code at a terminal that it made itself. The code stops a
session that was talked into something. It doesn't stop a program built for it.
Nor does anything make a model treat a note as data; the frame only helps.

**Between two machines**, over a tailnet, we tried SSH and `moult serve` with a store
on a Linux server and agents on a Linux machine and on a Mac: lines killed, Moult
killed, and the whole server reset without warning (from Linux only), each while
agents were writing. Every note that had been confirmed was there, and none twice
after it was sent again. Forged names, a credential taken away in use, a network cut
off and two agents on one key were tried too. No model took part.

## The program for Macs

It is experimental. Rattle itself makes no programs for Macs, so ours comes from an
unofficial port, [xymoxy/rattle](https://github.com/xymoxy/rattle), at commit
`a841c50c11ee0b7308b79d8dcfe4cc46de33b1bd`. Every proof above is checked in that build too,
but it says less:

- **The proofs stop before the machine code.** They hold for the program down to
  MIR, a form inside the compiler. The step from there to ARM instructions, the
  runtime, the file format and the calls to macOS are tested by the port's
  makers and not proved. On x86-64 the compiler's own step to machine code is
  verified, says the port's README.
- **What we tested on a Mac** is every quick test of Moult, and writers killed at
  random moments. The full disk was only tried on Linux. The install line and
  Homebrew were tried with 0.3.1 on a Mac with Apple silicon and macOS 15: install,
  selftest, a note, a search, and `setup` for Codex and back. An upgrade with
  `brew` on a Mac wasn't tried.
- **The port's library has gaps.** Three that Moult ran into: it can't say whether
  there is a terminal, where the program is, or where a link leads. Moult finds the
  first two out in another way, and `setup` leaves settings alone that are a link.
- The program is signed only "ad hoc": the signature shows that the file is
  whole, not who made it. For that there is the checksum.
