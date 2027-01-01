"""Plays a release through with made-up versions: the install line works at every step, and a
step taken too early is red. Nothing is downloaded."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import platform
import re
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

from ci import published, quick

OLD, NEW = "9.8.7", "9.9.0"
SCRIPT = (published.ROOT / "install.sh").read_text()


def release(folder, version):
    """The public files of a made-up version, whose program only says its version."""
    folder.mkdir()
    for system in ("linux-x86_64", "macos-arm64"):
        program = f"#!/bin/sh\n# {system}\necho 'moult {version}'\n".encode()
        about = tarfile.TarInfo("moult")
        about.size, about.mode = len(program), 0o755
        with tarfile.open(folder / f"moult-{version}-{system}.tar.gz", "w:gz") as archive:
            archive.addfile(about, io.BytesIO(program))
    return {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in folder.iterdir()}


def script(version, linux, mac):
    text = SCRIPT
    for name, value in (("version", version), ("linux_sha256", linux), ("mac_sha256", mac)):
        text, count = re.subn(rf"(?m)^    {name}=.*$", f"    {name}='{value}'", text)
        assert count == 1, name
    return text


class InstallLine(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.room = Path(room.name)
        self.sums = {version: release(self.room / version, version) for version in (OLD, NEW)}
        self.public = {OLD}
        self.trouble = None

    def sums_of(self, version):
        if self.trouble:
            raise self.trouble
        if version not in self.public:
            raise urllib.error.HTTPError("made up", 404, "Not Found", None, None)
        return self.sums[version]

    def filled(self, version, linux=None, mac=None):
        sums = lambda of, system: self.sums[of][f"moult-{of}-{system}.tar.gz"]
        return script(version, sums(linux or version, "linux-x86_64"), sums(mac or version, "macos-arm64"))

    def is_green(self, text):
        said = io.StringIO()
        with patch.object(published, "sums_of", self.sums_of), patch.object(published, "bad", 0), contextlib.redirect_stdout(said):
            published.installer(text)
            return not published.bad and "FAIL" not in said.getvalue()

    def version_check(self, sources, text):
        """What quick.py says about a tree with this version everywhere but in install.sh."""
        tree, here, errors = self.room / "tree", os.getcwd(), []
        files = ["MODULE.bazel", "mcp/src/lib.rt", "packaging/homebrew/moult.rb", "server.json"]
        files += [f"packaging/plugins/{name}" for name in ("claude/.claude-plugin/plugin.json", "codex/.codex-plugin/plugin.json", "copilot/plugin.json", "common/plugin.json")]
        now = re.search(r'^    version = "([^"]+)"', (published.ROOT / "MODULE.bazel").read_text(), re.M)[1]
        for name in files:
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            (tree / name).write_text((published.ROOT / name).read_text().replace(now, sources))
        (tree / "install.sh").write_text(text)
        try:
            os.chdir(tree)
            quick.version([], errors)
        finally:
            os.chdir(here)
        return errors

    def installs(self, text, version):
        if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
            return
        (self.room / "install.sh").write_text(text)
        target = self.room / "bin"
        env = {"PATH": os.environ["PATH"], "HOME": str(self.room), "MOULT_BIN": str(target), "MOULT_RELEASE_URL": f"file://{self.room / version}"}
        done = subprocess.run(["sh", self.room / "install.sh"], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(subprocess.check_output([target / "moult"], text=True), f"moult {version}\n")

    def test_the_line_works_at_every_step_of_a_release(self):
        before, after = self.filled(OLD), self.filled(NEW)
        # The version's pull request, and main after its merge: the new sources, the old line.
        self.assertEqual(self.version_check(NEW, before), [])
        self.assertTrue(self.is_green(before))
        self.installs(before, OLD)
        # The new files are public. The line still is the old one, until its own pull request.
        self.public.add(NEW)
        self.assertTrue(self.is_green(before))
        self.assertEqual(self.version_check(NEW, after), [])
        self.assertTrue(self.is_green(after))
        self.installs(after, NEW)

    def test_a_version_that_is_not_public_is_red(self):
        self.assertFalse(self.is_green(self.filled(NEW)))

    def test_version_and_both_checksums_count_together(self):
        self.public.add(NEW)
        for version, linux, mac in ((NEW, OLD, OLD), (NEW, NEW, OLD), (NEW, OLD, NEW), (OLD, NEW, NEW)):
            with self.subTest(version=version, linux=linux, mac=mac):
                self.assertFalse(self.is_green(self.filled(version, linux, mac)))
        twice = self.filled(NEW) + f"    version='{OLD}'\n"
        self.assertFalse(self.is_green(twice))

    def test_files_that_cannot_be_read_are_an_error(self):
        for trouble in (urllib.error.HTTPError("made up", 503, "busy", None, None), urllib.error.URLError("no network"), TimeoutError()):
            self.trouble = trouble
            with self.subTest(trouble=trouble), self.assertRaises(type(trouble)):
                self.is_green(self.filled(OLD))

    def test_the_line_is_never_newer_than_the_sources(self):
        self.assertTrue(any("is newer than" in error for error in self.version_check(OLD, self.filled(NEW))))
        self.assertTrue(any("is newer than" in error for error in self.version_check(OLD, script("9.10.0", "a" * 64, "b" * 64))))


class Archives(unittest.TestCase):
    def packed(self, *changes, wanted=published.PROGRAM):
        """The list of a made-up archive: the wanted files, then these changes to their entries."""
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            entries = {name: tarfile.TarInfo(name) for name in wanted}
            for name, entry in entries.items():
                entry.mode = wanted[name] & 0o7777
            for change in changes:
                change(entries)
            for entry in entries.values():
                archive.addfile(entry, io.BytesIO(b""))
        return published.packed(data.getvalue())

    def test_an_archive_holds_just_its_files(self):
        self.assertEqual(self.packed(), published.PROGRAM)

        def more(entries):
            entries["x"] = tarfile.TarInfo("notes.txt")

        def twice(entries):
            entries["x"] = tarfile.TarInfo("moult")
            entries["x"].mode = 0o755

        def link(entries):
            entries["LICENSE"].type, entries["LICENSE"].linkname = tarfile.SYMTYPE, "/etc/hosts"

        changes = {
            "one more": more, "one twice": twice, "a link": link,
            "one missing": lambda entries: entries.pop("README"),
            "anybody may write": lambda entries: setattr(entries["moult"], "mode", 0o777),
            "runs as its owner": lambda entries: setattr(entries["moult"], "mode", 0o4755),
            "can't be run": lambda entries: setattr(entries["moult"], "mode", 0o644),
            "somebody's own": lambda entries: setattr(entries["moult"], "uid", 1000),
        }
        for about, change in changes.items():
            with self.subTest(about):
                self.assertNotEqual(self.packed(change), published.PROGRAM)

    def test_a_bundle_holds_just_its_files(self):
        def bundle(modes):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for name, mode in modes.items():
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = mode << 16
                    archive.writestr(entry, b"")
            return published.packed(data.getvalue())

        self.assertEqual(bundle(published.BUNDLE), published.BUNDLE)
        self.assertNotEqual(bundle(published.BUNDLE | {"more": 0o100644}), published.BUNDLE)
        self.assertNotEqual(bundle(published.BUNDLE | {"LICENSE": 0o120644}), published.BUNDLE)


if __name__ == "__main__":
    unittest.main()
