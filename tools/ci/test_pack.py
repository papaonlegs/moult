"""Exercise the release packer with headers and text made up for the test."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import pack


class Packing(unittest.TestCase):
    def test_archives_and_installer_share_the_release_checksums(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            linux = work / "linux"
            mac = work / "mac"
            linux.write_bytes(b"\x7fELF\x02\x01\x01" + bytes(9) + struct.pack("<HH", 2, 62) + bytes(48))
            mac.write_bytes(struct.pack("<8I", 0xfeedfacf, 0x0100000c, 0, 2, 0, 0, 0, 0))
            out = work / "out"

            # Never execute the synthetic headers, even on their matching hosts.
            with patch("pack.platform.system", return_value="Fixture"), patch(
                "sys.argv", ["pack.py", "--installer", "9.8.7", str(linux), str(mac), str(out)]
            ):
                pack.main()

            sums = dict(line.split()[::-1] for line in (out / "SHA256SUMS").read_text().splitlines())
            self.assertEqual(len(sums), 3)
            for artifact, stored in sums.items():
                self.assertEqual(hashlib.sha256((out / artifact).read_bytes()).hexdigest(), stored)
            for target, program in zip(pack.PLATFORMS, (linux, mac)):
                name = f"moult-9.8.7-{target}.tar.gz"
                self.assertEqual((out / f"moult-{target}.tar.gz").read_bytes(), (out / name).read_bytes())
                with tarfile.open(out / name) as archive:
                    self.assertEqual(archive.extractfile("moult").read(), program.read_bytes())
                    self.assertEqual(archive.getmember("moult").mode, 0o755)
                self.assertIn(sums[name], (out / "install.sh").read_text())
                self.assertIn(sums[name], (out / "moult.rb").read_text())
            bundle = "moult-9.8.7.mcpb"
            with zipfile.ZipFile(out / bundle) as archive:
                self.assertEqual(json.loads(archive.read("manifest.json"))["version"], "9.8.7")
                self.assertEqual(archive.read("server/linux-x86_64/moult"), linux.read_bytes())
            self.assertEqual(json.loads((out / "server.json").read_text())["packages"][0]["fileSha256"],
                             sums[bundle])
            subprocess.run(["sh", "-n", out / "install.sh"], check=True)

    def test_read_program_rejects_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "program"
            path.write_text("made-up program")
            with self.assertRaisesRegex(ValueError, "expected a linux-x86_64 executable"):
                pack.read_program(path, "linux-x86_64", "9.8.7")
