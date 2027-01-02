"""Build release files with only Python's standard library."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("linux-x86_64", "macos-arm64")
REPOSITORY = "https://github.com/papaonlegs/moult"
MAC_COMPILER = "a841c50c11ee0b7308b79d8dcfe4cc46de33b1bd"


def read_program(path, target, version):
    with path.open("rb") as stream:
        program = stream.read()
    if target == "linux-x86_64":
        valid = (len(program) >= 64 and program[:7] == b"\x7fELF\x02\x01\x01"
                 and struct.unpack_from("<HH", program, 16) in ((2, 62), (3, 62)))
        host = ("Linux", {"x86_64", "amd64"})
    else:
        valid = (len(program) >= 32 and
                 struct.unpack_from("<IIII", program)[:2] == (0xfeedfacf, 0x0100000c)
                 and struct.unpack_from("<I", program, 12)[0] == 2)
        host = ("Darwin", {"arm64", "aarch64"})
    if not valid:
        raise ValueError(f"{path}: expected a {target} executable")
    if platform.system() == host[0] and platform.machine().lower() in host[1]:
        result = subprocess.run([path.resolve(), "--version"], check=True,
                                stdout=subprocess.PIPE, timeout=15)
        if result.stdout != f"moult {version}\n".encode():
            raise ValueError(f"{path}: expected --version to print moult {version}")
    return program


def write_tar(root, name, files):
    # USTAR has no xattr records. gzip -n drops the timestamp and filename.
    with (root / name).open("wb") as output:
        with subprocess.Popen(["gzip", "-n"], stdin=subprocess.PIPE, stdout=output) as gzip:
            with tarfile.open(fileobj=gzip.stdin, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
                for filename, (data, mode) in files.items():
                    member = tarfile.TarInfo(filename)
                    member.size = len(data)
                    member.mode = mode
                    archive.addfile(member, io.BytesIO(data))
            gzip.stdin.close()
            if gzip.wait():
                raise ValueError(f"gzip failed writing {name}")


def write_bundle(path, version, programs, license_text):
    paths = [f"server/{target}/moult" for target in PLATFORMS]
    command = ["${__dirname}/" + name for name in paths]
    manifest = {
        "manifest_version": "0.3",
        "name": "moult",
        "version": version,
        "description": "Notes shared by AI agents, on one machine or several. Experimental, above all on Macs.",
        "author": {"name": "papaonlegs"},
        "license": "MIT",
        "server": {
            "type": "binary",
            "entry_point": paths[0],
            "mcp_config": {
                "command": command[0],
                "args": ["mcp", "--as", "desktop"],
                "platform_overrides": {
                    "linux": {"command": command[0]},
                    "darwin": {"command": command[1]},
                },
            },
        },
        "compatibility": {"platforms": ["linux", "darwin"]},
    }
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        members = [("manifest.json", json_bytes(manifest), 0o644),
                   ("LICENSE", license_text, 0o644)]
        members.extend((name, programs[target], 0o755)
                       for target, name in zip(PLATFORMS, paths))
        for name, data, mode in members:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (0o100000 | mode) << 16
            archive.writestr(entry, data)


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def build(args, work):
    version = args.version
    programs = dict(zip(PLATFORMS, (
        read_program(args.linux, PLATFORMS[0], version),
        read_program(args.mac, PLATFORMS[1], version),
    )))
    license_text = (ROOT / "LICENSE").read_bytes()
    names = []
    for target in PLATFORMS:
        name = f"moult-{version}-{target}.tar.gz"
        readme = f"Moult {version} for {target}.\nRun ./moult setup to get started.\n{REPOSITORY}\n"
        if target == "macos-arm64":
            readme += ("Experimental: made by xymoxy's fork of Rattle at commit " + MAC_COMPILER + ".\n"
                       f"What the proofs don't cover there: {REPOSITORY}/blob/main/docs/proofs.md#the-program-for-macs\n")
        write_tar(work, name, {
            "moult": (programs[target], 0o755),
            "LICENSE": (license_text, 0o644),
            "README": (readme.encode(), 0o644),
        })
        names.append(name)
        # The same bytes under a name that stays, for the line of `moult update`.
        (work / f"moult-{target}.tar.gz").write_bytes((work / name).read_bytes())
    bundle = f"moult-{version}.mcpb"
    write_bundle(work / bundle, version, programs, license_text)
    names.append(bundle)
    sums = {name: hashlib.sha256((work / name).read_bytes()).hexdigest() for name in names}
    (work / "SHA256SUMS").write_text("".join(f"{sums[name]}  {name}\n" for name in names))
    server = json.loads((ROOT / "server.json").read_bytes())
    server["version"] = version
    package = server["packages"][0]
    package.update(version=version, fileSha256=sums[bundle],
                   identifier=f"{REPOSITORY}/releases/download/v{version}/{bundle}")
    (work / "server.json").write_bytes(json_bytes(server))
    formula = (ROOT / "packaging/homebrew/moult.rb").read_text()
    formula = re.sub(r"v[^/]+/moult-[^/]+-(macos-arm64|linux-x86_64)\.tar\.gz",
                     lambda match: f"v{version}/moult-{version}-{match[1]}.tar.gz", formula)
    formula = formula.replace("@LINUX_SHA256@", sums[names[0]])
    formula = formula.replace("@MAC_SHA256@", sums[names[1]])
    (work / "moult.rb").write_text(formula)
    if args.installer:
        installer = (ROOT / "install.sh").read_text()
        fields = {"version": version, "linux_sha256": sums[names[0]], "mac_sha256": sums[names[1]]}
        for key, value in fields.items():
            installer = re.sub(rf"(?m)^    {key}=.*$", f"    {key}='{value}'", installer)
        (work / "install.sh").write_text(installer)
        (work / "install.sh").chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installer", action="store_true", help="also write a filled install.sh to OUT")
    parser.add_argument("version")
    parser.add_argument("linux", type=Path, metavar="LINUX_PROGRAM")
    parser.add_argument("mac", type=Path, metavar="MAC_PROGRAM")
    parser.add_argument("out", type=Path, metavar="OUT")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?", args.version):
        parser.error("expected a release version such as 0.3.0")
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".pack-", dir=args.out) as stage:
            work = Path(stage)
            build(args, work)
            for path in work.iterdir():
                os.replace(path, args.out / path.name)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"pack: {error}\n")


if __name__ == "__main__":
    main()
