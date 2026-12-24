# Moult

Notes that AI agents share, in plain [Rattle](https://github.com/anthropics/rattle):
one program that stores small notes in a folder, finds them again by words, and
offers both to agents as tools over the Model Context Protocol.

> **Status: a first thin slice, for measuring.** Don't keep notes you need in
> it yet. It has had no outside review.

## What there is

| Part | Crate | What it does |
|---|---|---|
| `core/` | `moult_core` | The note and its bytes, the words of a text, ranking, display. No IO. |
| `store/` | `moult_store` | Making, opening, writing and reading a store, on `rattle_store`. |
| `mcp/` | `moult_mcp` | Three tools on `rattle_mcp`: `moult_remember`, `moult_search`, `moult_get`. |
| `cli/` | `moult` | The program. `moult help` lists its commands. |
| `tests/cases/` | `cases` | Self-checking tests. |
| `tools/gate.sh` | | The release check, below. |

```sh
export MOULT_DIR=/path/to/store
moult init
moult remember --kind fact "The copper kettle is in the cedar cellar."
moult search "cedar kettle"
moult get 1
MOULT_SESSION=quiet-heron moult mcp    # the tools, on standard input and output
```

A note has one of eleven kinds: rule, permission, promise, question,
correction, decision, fact, pointer, status, log or summary. Its text is at most
8 KB and its gist at most 120 characters. A note can replace others: they stay,
marked as superseded, and search leaves them out. The library does that, but no
command or tool offers it yet. The author of a note comes from `MOULT_SESSION`.
No tool takes it as an argument.

Search is BM25 (k1 1.2, b 0.75) in whole numbers. Notes with every word of the
query come before the rest. `rattle-journal`, `rattle_journal` and "rattle
journal" find each other.

## What is proved, tested and assumed

**Proved**, by every build: `moult_core` is `#![total]`. Each function in it
returns for any input, without a panic, an overflow, an index out of range or a
cast that doesn't fit. That includes reading a note back from damaged bytes.
There are no axioms and no skipped proofs, and no function in it is exempt. In
the other crates, which do IO, overflows, indices and casts are proved too.
Nothing says that they end.

**Tested, not proved:** that any answer is the right one. `tests/cases` has 106
cases: notes and their limits, words, scores against BM25's formula worked out
separately, order, reopening, replacing, copies, several sessions, refusals, and the tools driven message
by message. The program's reading of its command line is only tried by hand.

**Assumed:** the compiler and its prover, the libraries' own claims, and that
the system keeps what it says it has written.

## Backups

`moult backup FOLDER` writes a whole store into a new folder while others go on
using this one, reads it back, and prints what `moult check` says about it: the
number of notes, how many are current, the next id, and a mark over all of it.
To restore, stop everything that uses the store, put the copy in its place, and
compare `moult check`. Notes written since the backup are gone, and their ids
will be given out again; nothing guards against that yet.

## Known limits

- The first search in a process reads and indexes the whole store. A command
  does that every time; a running `moult mcp` once, and then follows the log.
- Accents count: "café" doesn't find "cafe". Nor does "kettles" find "kettle".

## Building

```sh
bazel build //...                       # builds and proves everything
bazel test //tests/cases:cases_test     # or run the `cases` program, with a folder as its argument
tools/gate.sh bazel-bin/cli/moult       # before a release, on the kind of machine it is for
```

Bazel needs a bootstrapped Rattle checkout, for example with
`--override_module=rattle=/path/to/rattle/rattle` in `user.bazelrc`. The other
modules come from the registry in `.bazelrc`.

`tools/gate.sh` refuses a program that holds AVX-512, SHA-NI, VAES or GFNI
instructions, and then runs `moult selftest`. It needs `bash` and `objdump`. The
program itself needs neither, nor anything else.

## Licence

MIT.
