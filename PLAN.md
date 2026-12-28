# Plan for the proved core (steps 4 and 5 of the build plan)

`moult_core` decides; the shell stores. Everything a decision may look at is in a
small `Head`, one per record. Texts stay outside the model. The model is a list
of heads, and every theorem below is about functions over that list.

## Types

- `Trust`: `Outside`, `Agent`, `Reported`, `User`, in this order.
- `Kind`: the eleven there are now.
- `Place`: `Here`, `Archived`, `Purged`.
- `Head { id, kind, trust, author, scope, key, to, recorded, replaced_by, replaced_at,
  closed_at, place, open, spoken, origin }`
  - `replaced_by`: 0, or the id that took its place. **It is set once and never
    cleared.** Withdrawing a wrong replacement marks the *newer* record as
    withdrawn (`replaced_by` = its own id) and leaves the older one replaced.
    So "replaced" and "where it is" are two fields, and no move between places can
    touch the first.
  - `closed_at`: 0 while a promise or question is open.
  - `open`: its author lets anyone in its scope replace it.
  - `spoken`: its source is the user's own words, whatever kind it was given.
  - `origin`: `Written`, or `Imported { signed: bool }`.
- `Writer { channel: Trust, author }`. The shell makes it: `User` only after a
  code typed at a terminal, `Outside` when the caller says the text is somebody
  else's, `Reported` when the user's words are quoted, else `Agent`.

## Who may do what

- `Outside` can't be a rule, permission or correction (row 7, first half).
- `may_change(writer, head)`: the channel is `User`; or the writer is the author;
  or the head is `open`. An `Outside` writer may change `Outside` heads only.
- Trust never goes down: a record is replaced only by one of the same or higher
  trust, except by its own author among `Agent` and `Reported`.
- A rule or permission is replaced only by one of the same kind, unless the
  channel is `User`. Retiring one without a successor needs `User`.
- `close(writer, head)`: whoever may change it, and for a question also the
  session it is addressed to.
- `decide(writer, new, heads)` answers `Refused(why)` or
  `Accepted { replaces, disputes }`. Refused when: an id isn't there; one is
  replaced already (names the newer one); the writer may not change it (says to
  file a dispute). A key that a current record in that scope holds puts that
  holder in `replaces`, or refuses with its id.

## Views

- `is_current(head)`: `Here`, `replaced_by` = 0, and for promises and questions
  `closed_at` = 0.
- Obligations: current rules, permissions, corrections, promises, questions, and
  every current head that is `spoken`.
- Current knowledge: current decisions, facts, pointers, statuses.

## What may leave (all times in seconds, `now` is given)

| What | When |
|---|---|
| Log, `Written`, not `spoken` | 7 days after `recorded`, or covered by a summary of its author's that is current |
| Anything `Imported` | only if `signed`, and then as its kind says |
| Replaced status | 2 days after `replaced_at` |
| Replaced decision, fact, pointer | 30 days after `replaced_at` |
| Closed promise or question | 14 days after `closed_at` |
| Summary | when replaced |
| Rule, permission, correction, open promise or question, anything `spoken` | never |

A `recorded` in the future never counts as old. No subtraction that can wrap.

## To prove, in this order

| Row | Contract |
|---|---|
| 2 | Every id in `replaces` of an `Accepted` names a head that `may_change` allows and that isn't replaced. `may_change` true means: channel `User`, or the same author, or `open`. |
| 3 | What `current` returns has `replaced_by` = 0 and is `Here`. |
| 7a | An accepted `Outside` record isn't a rule, permission or correction, and an accepted record has trust `User` only if the channel is `User`. |
| 4 | No id in a forgetting plan names a protected head. "Protected" is spelled out in `specs/`, not by calling the planner's own test. |
| 6 | After `archive`, `restore`, `purge` or `withdraw`, every head that was replaced still is; `restore` never makes a purged one come back. |
| 5 | Applying a plan leaves both views as they were, as lists. |

Each row: the contract, then one planted bug that makes the build fail.

## Later releases

- **The Mac program is built with Open Rattle.** Until then it is built with
  xymoxy's port, as before. It moves when three things are true: Open Rattle's
  Mac port is merged, it has the network calls that `moult serve` needs, and all
  of Moult's tests pass with it on a Mac.
