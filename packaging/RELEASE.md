# Release Moult

Everywhere the Mac program is offered, call it experimental. The
compiler and its commit stand beside the download: in `README.md`, the release notes,
the archive (`MAC_COMPILER` in `tools/pack.py`) and `docs/proofs.md`, to which the
installer and the formula link.

1. Set `V` to the version without the leading `v`. Check that the source and
   the plugin manifests use that version. Keep both release executables from
   that source. Build and test on the supported targets. On Linux, run
   `tools/gate.sh "$LINUX_PROGRAM"` and the installer fixture below. Check the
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
   Quick checks and Proofs and tests green. It never holds an `install.sh` without
   the checksums of its version, so the pull request waits for them:

   - Open the pull request with the release's source. The version check wants the
     new version everywhere, so `install.sh` and the formula name it already, and
     `install.sh` still has the checksums of the version before: it would refuse
     the download, which is why this isn't merged yet. When both checks are green,
     tag that commit `v$V`. Don't merge yet. The check "Ready to merge" stays red
     until the last of these steps; merged before, the public install line refuses.
   - Create a release for the tag as a **pre-release**, with the two `.tar.gz` files,
     `moult-$V.mcpb` and `SHA256SUMS`. The version before stays the latest one.
     Confirm that the public assets download and match the sums.
   - Copy the generated `install.sh` to the root of the branch, keep it executable,
     commit and push it. When both checks are green again, merge with a merge
     commit, so that the tag stays in the history of `main`.
   - From the tag on, a fault means a new version. The tag never moves, and the
     pre-release never becomes the latest.

4. **Homebrew tap, as `papaonlegs`.** Create `papaonlegs/homebrew-tap` if
   needed. In that checkout copy `$out/moult.rb` to `Formula/moult.rb`. With
   the tap added, run `brew trust --formula papaonlegs/tap/moult` and
   `brew audit --strict papaonlegs/tap/moult`,
   `brew style Formula/moult.rb`, `brew install papaonlegs/tap/moult`, and
   `brew test papaonlegs/tap/moult`. Commit and push the formula after the
   checks pass.

   Then make the release the latest one: `gh release edit "v$V" --prerelease=false
   --latest`. Test the public install command and `brew` on each target. The switch
   should start the workflow Released Moult; if it doesn't, run it by hand.

5. **MCP Registry.** Making the release the latest one starts the workflow MCP
   Registry. It compares the public bundle with `SHA256SUMS`, fills the checksum
   into the tag's `server.json` and publishes that by GitHub's own sign-in, without
   a login or a stored key. If it doesn't start, run it by hand from `main`; a
   version that is listed already is left alone. Verify that the Registry lists
   `io.github.papaonlegs/moult` at `$V`.
   Without the workflow: `mcp-publisher login github`, as `papaonlegs`, and
   `mcp-publisher publish "$out/server.json"`.
   [Publisher CLI reference](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/cli/commands.md)
