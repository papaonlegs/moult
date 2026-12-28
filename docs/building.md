# Building Moult

```sh
bazel build //...                       # builds and proves everything
bazel test //...                        # the tests that need no terminal
tests/disk/run.sh ./moult ./kill         # a full disk, a stopped writer (needs sudo)
soak /tmp/store 60                      # tests/soak: months of notes in minutes
tests/terminal/run.sh ./moult           # what a person can do and a session can't
tests/feedback/run.sh ./moult          # offline issue drafts and their privacy checks
tests/setup/run.sh ./moult              # every program set up, in a home folder of its own
tests/agree/run.sh ./agree 1 10000      # random steps next to a plain model
tests/fuzz/run.sh ./fuzz 1 10000        # random and changed bytes for every reader
tests/kill/run.sh ./kill 60 4           # writers killed at random moments
tests/readers/run.sh ./moult ./kill     # ten readers beside four busy writers
tools/gate.sh ./moult                   # before a release, on the kind of machine it is for
```

The released programs are made this way: the one for Linux with Rattle itself, the
one for Macs, on a Mac, with [xymoxy's fork](proofs.md#the-program-for-macs), and
`tools/pack.sh` packs both.

Bazel needs a bootstrapped Rattle checkout, for example with
`--override_module=rattle=/path/to/rattle/rattle` in `user.bazelrc`. The other
modules come from the registry in `.bazelrc`. The scripts need bash, `script`
(on macOS `expect`), python3 for `tests/setup`, and `objdump`; the program needs nothing.
