# Contributing to Moult

Tell us what you want to do, report a bug, or share feedback using the issue
forms. Use made-up examples. Leave out your notes, keys and other private text.

See [Building Moult](docs/building.md) for the compiler, proofs and local tests.
The quick checks use Bash, Python and Ruby and can run without Rattle. See
[Quick checks](.github/workflows/quick.yml) for the commands.

Changes reach `main` by pull request, with the quick checks and the full build
green. That holds for the maintainers too.

## Rattle on GitHub Actions

[Proofs and tests](.github/workflows/build.yml) builds the pinned Rattle
compiler on `main` when the compiler cache is empty. It builds the upstream
stages from source, compares the last two stages and checks the final SHA-256.
The cached file is 112 MB before compression. An independent build of this
commit on a standard GitHub runner took about four hours with 24 GiB of swap.
On a cache hit, CI restores the compiler and starts the Moult build without
running the compiler stages. [Independent build log](https://github.com/CS21B043/rattle-bench/actions/runs/50370021049/job/155394213504)

The first run on `main` seeds the cache. If GitHub evicts it, rerun
**Proofs and tests** on `main` and then rerun the failed PR or nightly job.
If a cache entry has the right key and the wrong bytes, a maintainer can
delete it in Actions before reseeding. The consumers check the compiler's
SHA-256 before running it. A pull request uses a restore-only action and
GitHub scopes any cache writes from a pull request to its own merge ref.
A maintainer who can change `main` can change the pinned source and checksum.
[GitHub cache access rules](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching#restrictions-for-accessing-a-cache)
