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


class NameThatStays(unittest.TestCase):
    """The archives without a version in their name, which `moult update` is fed with."""

    def is_green(self, version, public):
        files = {"linux": b"linux " + version.encode(), "mac": b"mac " + version.encode()}
        names = {"moult-linux-x86_64.tar.gz": files["linux"], "moult-macos-arm64.tar.gz": files["mac"], **public}
        with patch.object(published, "bad", 0), contextlib.redirect_stdout(io.StringIO()):
            published.unnamed(version, files, lambda _, name: names[name])
            return not published.bad

    def test_same_bytes(self):
        self.assertTrue(self.is_green("0.7.3", {}))
        self.assertTrue(self.is_green("0.10.0", {}))

    def test_other_bytes(self):
        for version in ("0.7.3", "0.10.0", "1.0.0"):
            self.assertFalse(self.is_green(version, {"moult-linux-x86_64.tar.gz": b"linux 0.7.2"}))
            self.assertFalse(self.is_green(version, {"moult-macos-arm64.tar.gz": b"linux " + version.encode()}))

    def test_a_missing_file_is_an_error(self):
        def missing(_, name):
            raise urllib.error.HTTPError("made up", 404, "Not Found", None, None)
        with self.assertRaises(urllib.error.HTTPError):
            published.unnamed("0.7.3", {}, missing)

    def test_releases_before_have_none(self):
        for version in ("0.7.2", "0.6.14", "0.4.8"):
            self.assertTrue(self.is_green(version, {"moult-linux-x86_64.tar.gz": b""}))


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


class BesideTheLine(unittest.TestCase):
    """What of install.sh may change without being read by hand: a version and two checksums."""
    BEFORE = script(OLD, "a" * 64, "b" * 64)
    AFTER = script(NEW, "c" * 64, "d" * 64)
    CHECKSUM = """    [ "${actual%% *}" = "$checksum" ] || fail"""

    def is_green(self, now, before=BEFORE, rights=("100755", "100755")):
        said = io.StringIO()
        with patch.object(published, "bad", 0), contextlib.redirect_stdout(said):
            published.same_but_its_lines((rights[0], before.encode()), (rights[1], now.encode()))
            red = published.bad
        self.assertEqual(bool(red), "changed outside its three lines: the reviewer reads this by hand" in said.getvalue())
        return not red

    def changed(self, old, new):
        self.assertEqual(self.AFTER.count(old), 1, old)
        return self.AFTER.replace(old, new)

    def test_the_three_lines_may_change(self):
        self.assertTrue(self.is_green(self.AFTER))
        self.assertTrue(self.is_green(self.BEFORE))

    def test_anything_else_is_red(self):
        version, linux = f"    version='{NEW}'\n", f"    linux_sha256='{'c' * 64}'\n"
        whole = next(one for one in self.AFTER.splitlines(True) if one.startswith(self.CHECKSUM))
        for what, now in {
            "no comparison of the checksum": self.changed(whole, ""),
            "a comparison that always fits": self.changed('= "$checksum" ]', '= "${actual%% *}" ]'),
            "a fourth line": self.changed(version, version + "    mirror='https://example.org'\n"),
            "something behind the version": self.changed(version, f"    version='{NEW}'; checksum=\n"),
            "a comment behind the version": self.changed(version, f"    version='{NEW}' # new\n"),
            "a blank behind the version": self.changed(version, f"    version='{NEW}' \n"),
            "something behind a checksum": self.changed(linux, linux[:-1] + " mac_sha256=\n"),
            "a second version": self.changed(version, version * 2),
            "a second version further down": self.AFTER + version,
            "a second version in another form": self.changed(version, version + f"    version={OLD}\n"),
            "no version": self.changed(version, ""),
            "a version without quotes": self.changed(version, f"    version={NEW}\n"),
            "a version in double quotes": self.changed(version, f'    version="{NEW}"\n'),
            "a version that is a command": self.changed(version, "    version='$(id)'\n"),
            "a short checksum": self.changed("c" * 64, "c" * 63),
            "lines in another order": self.changed(version + linux, linux + version),
            "another end of line": self.changed(version, version[:-1] + "\r\n"),
            "other ends of all lines": self.AFTER.replace("\n", "\r\n"),
            "no end of the last line": self.AFTER[:-1],
        }.items():
            with self.subTest(what):
                self.assertFalse(self.is_green(now))

    def test_two_versions_are_red_if_the_base_has_them_too(self):
        twice = lambda text, version: text + f"    version='{version}'\n"
        self.assertFalse(self.is_green(twice(self.AFTER, NEW), before=twice(self.BEFORE, OLD)))

    def test_rights_and_kind_count(self):
        for rights in (("100755", "100644"), ("100644", "100755"), ("100644", "100644"), ("100755", "120000")):
            with self.subTest(rights=rights):
                self.assertFalse(self.is_green(self.AFTER, rights=rights))

    def test_against_a_branch(self):
        with tempfile.TemporaryDirectory() as room:
            room = Path(room)
            git = lambda *args: subprocess.run(["git", "-C", room, "-c", "user.name=t", "-c", "user.email=t@example.org", *args], check=True, capture_output=True)

            def commit(text, rights=0o755):
                (room / "install.sh").write_text(text)
                (room / "install.sh").chmod(rights)
                git("add", "install.sh")
                git("commit", "-qm", "made up")

            def says(branch="main"):
                with patch.object(published, "ROOT", room), patch.object(published, "bad", 0), contextlib.redirect_stdout(io.StringIO()):
                    published.line(branch)
                    return "red" if published.bad else "green"

            git("init", "-q", "-b", "main")
            git("config", "core.fileMode", "true")
            commit(self.BEFORE)
            git("checkout", "-q", "-b", "next")
            self.assertEqual(says(), "green")
            commit(self.AFTER)
            self.assertEqual(says(), "green")
            commit(self.AFTER, 0o644)
            self.assertEqual(says(), "red")
            commit(self.changed('= "$checksum" ]', '= "${actual%% *}" ]'))
            self.assertEqual(says(), "red")
            # A base that can't be read, or has no such file, is an error and never a pass.
            git("checkout", "-q", "--orphan", "empty")
            git("rm", "-qf", "install.sh")
            git("commit", "-q", "--allow-empty", "-m", "made up")
            git("checkout", "-q", "next")
            for branch in ("gone", "origin/", "empty"):
                with self.subTest(branch=branch), self.assertRaises(subprocess.CalledProcessError):
                    says(branch)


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
