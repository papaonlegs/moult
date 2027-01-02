# Release Moult

Everywhere the Mac program is offered, call it experimental. The
compiler and its commit stand beside the download: in `README.md`, the release notes,
the archive (`MAC_COMPILER` in `tools/pack.py`) and `docs/proofs.md`, to which the
installer and the formula link.

1. Set `V` to the version without the leading `v`. Check that the source and
   the plugin manifests use that version. Keep both release executables from
   that source. Build and test on the supported targets. On Linux, run
   `tools/gate.sh "$LINUX_PROGRAM"` and the installer fixture below. Run the
   long tests of `.github/workflows/nightly.yml` on this commit too. Proofs and tests runs
   all of them but the one of the server's memory, which takes longer. One of its seeds is
   made from the commit, so a red one can come up on a pull request that didn't cause it.
   Look into it like any other, and never push it away with an empty commit. Check the
   Linux build on an x86-64-v3 CPU and update the installer if its CPU
   requirement changes. On macOS 15
   or later, run the arm64 program with `--version` and `selftest`, and verify its
   ad-hoc signature with `codesign --verify --strict "$MAC_PROGRAM"`. See
   [Building Moult](../docs/building.md).

2. Pack and check the release locally. `LINUX_PROGRAM` and `MAC_PROGRAM` are the
   paths to the real executables. This step needs Python 3 and gzip.

   ```sh
   out="out/$V"
   tools/pack.sh --installer "$V" "$LINUX_PROGRAM" "$MAC_PROGRAM" "$out"
   tests/install/run.sh "$LINUX_PROGRAM"
   (cd "$out" && shasum -a 256 -c SHA256SUMS)
   unzip -p "$out/moult-$V.mcpb" manifest.json > "$out/manifest.json"
   mcpb validate "$out/manifest.json"
   mcpb info "$out/moult-$V.mcpb"
   ```

   Validate the generated `server.json` against its [Registry schema](https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json).
   On macOS, extract the archive and bundle and verify each extracted
   executable with `codesign --verify --strict`. Install the bundle in a desktop
   client and call a tool, once without a store.

3. **GitHub, as `papaonlegs`.** `main` takes changes by pull request only, with
   Quick checks and Proofs and tests green. The public install line takes
   `install.sh` from `main`, so that file changes last:

   - Open the pull request with the release's source. The version check wants the
     new version everywhere but in `install.sh`, which goes on naming the version
     before, with its checksums. When the checks are green, tag that commit `v$V`
     and merge with a merge commit, so that the tag stays in the history of `main`.
   - Create a release for the tag as a **pre-release**, with the two `.tar.gz` files,
     the same two as `moult-linux-x86_64.tar.gz` and `moult-macos-arm64.tar.gz`, which
     `moult update` names, `moult-$V.mcpb` and `SHA256SUMS`. Compare each pair first
     (`cmp`): a file can't be added to a release later. The version before stays the latest one.
     Confirm that the public assets download and match the sums, and compare them
     with the tag: `python3 tools/ci/published.py release "v$V"`.
   - From the tag on, a fault means a new version. The tag never moves, and the
     pre-release never becomes the latest.

4. **The install line and Homebrew, together and last.** Nobody gets the new version
   by either before its upgrade was tried.

   - On a branch `install-$V` from `main`, copy the generated `install.sh` to the
     root, keep it executable, and open a pull request with nothing else. The check
     Published files wants the version and both checksums to be the public ones.
     Another one compares the rest of the file, and its rights, with `main`'s. It is
     red if anything else changed: then the reviewer reads the change by hand and
     says so in the pull request.
   - In `papaonlegs/homebrew-tap`, copy `$out/moult.rb` to `Formula/moult.rb` on a
     branch of the same name and push it. With the tap added and that branch checked
     out, run `brew trust --formula papaonlegs/tap/moult`,
     `brew audit --strict papaonlegs/tap/moult`, `brew style Formula/moult.rb` and
     `brew test papaonlegs/tap/moult`.
   - Try both ways on both systems, from the version before and back. The tap's branch
     has to be on GitHub before the run starts, or its Homebrew jobs are red:
     `gh workflow run released.yml --ref "install-$V" -f release="v$V"`.
   - When all eight jobs are green, one right after the other: merge the pull request,
     bring the tap's branch to its `main`, and make the release the latest one:
     `gh release edit "v$V" --prerelease=false --latest`. A daily run of Released
     Moult in between would be red, so look first that none is queued or running.
   - The switch starts the workflow Released Moult, now with what everybody gets; if
     it doesn't, run it by hand.

5. **MCP Registry.** Making the release the latest one starts the workflow MCP
   Registry. It compares the public bundle with `SHA256SUMS`, fills the checksum
   into the tag's `server.json` and publishes that by GitHub's own sign-in, without
   a login or a stored key. If it doesn't start, run it by hand from `main`; a
   version that is listed already is left alone. Verify that the Registry lists
   `io.github.papaonlegs/moult` at `$V`.
   Without the workflow: `mcp-publisher login github`, as `papaonlegs`, and
   `mcp-publisher publish "$out/server.json"`.
   [Publisher CLI reference](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/cli/commands.md)
