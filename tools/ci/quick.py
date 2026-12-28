"""Compiler-free checks for the files in the Git index."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlsplit


def tracked_files():
    data = subprocess.check_output(["git", "ls-files", "-z"])
    return [Path(os.fsdecode(name)) for name in data.split(b"\0") if name]


def syntax(files, errors):
    shellcheck = shutil.which("shellcheck")
    if not shellcheck:
        print("ShellCheck: not run (shellcheck is unavailable)")
    for path in files:
        if path.is_symlink():
            continue
        with path.open("rb") as stream:
            header = stream.read(512).split(b"\n", 1)[0]
        shebang = header.decode(errors="replace") if header.startswith(b"#!") else ""
        if path.suffix == ".py" or re.search(r"\bpython[23]?\b", shebang):
            try:
                compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
            except SyntaxError as error:
                errors.append(f"{path}:{error.lineno}: {error.msg}")
        if path.suffix != ".sh" and not re.search(r"\b(?:ba|da|k|z)?sh\b", shebang):
            continue
        shell = "sh" if re.search(r"[/ ](?:da)?sh\b", shebang) else "bash"
        if subprocess.run([shell, "-n", str(path)]).returncode:
            errors.append(f"{path}: shell syntax")
        # Existing scripts use deliberate splitting and inline shell fixtures.
        if shellcheck and subprocess.run([shellcheck, "--severity=error", str(path)]).returncode:
            errors.append(f"{path}: ShellCheck error")


def markdown(path):
    fence = None
    for line in path.read_text().splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        else:
            yield line


def anchors(path):
    counts = Counter()
    for line in markdown(path):
        yield from re.findall(r'<a\s+(?:id|name)="([^"]+)"', line)
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if heading:
            name = re.sub(r"[^\w -]", "", heading[1].lower()).replace(" ", "-")
            yield f"{name}-{counts[name]}" if counts[name] else name
            counts[name] += 1


def links(files, errors):
    indexed = set(files)
    destination = r"(?:<([^>]+)>|([^\s)]+))"
    local_links = re.compile(r"\]\(\s*" + destination + r"|^\s*\[[^]]+\]:\s*" + destination
                             + r'|<(?:a|img)\b[^>]*?\b(?:href|src)="([^"]+)"')
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        for line in markdown(path):
            for match in local_links.finditer(line):
                url = next(part for part in match.groups() if part)
                address = urlsplit(url)
                if address.scheme or address.netloc:
                    continue
                name = unquote(address.path)
                if name.startswith("/"):
                    target = Path(name.lstrip("/"))
                elif name:
                    target = Path(os.path.normpath(path.parent / name))
                else:
                    target = path
                tracked = target in indexed or any(target in file.parents for file in files)
                if not tracked:
                    errors.append(f"{path}: missing local link {url}")
                elif address.fragment and target.suffix.lower() == ".md":
                    if unquote(address.fragment) not in set(anchors(target)):
                        errors.append(f"{path}: missing anchor in {url}")


def version(_files, errors):
    expected = r'([0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?)'

    def find(path, pattern, count=1):
        found = re.findall(pattern, Path(path).read_text(), re.MULTILINE)
        if len(found) != count:
            errors.append(f"{path}: expected {count} version declaration(s), found {len(found)}")
        return found

    canonical = find("MODULE.bazel", r'^    version = "' + expected + r'",')
    if not canonical:
        return
    release = canonical[0]
    declarations = {
        "mcp/src/lib.rt": find("mcp/src/lib.rt", r'^pub const VERSION: &str = "' + expected + r'";'),
        "install.sh": find("install.sh", r"^    version='" + expected + r"'$"),
        "packaging/homebrew/moult.rb": find(
            "packaging/homebrew/moult.rb",
            r"/releases/download/v" + expected + r"/moult-" + expected + r"-(?:macos-arm64|linux-x86_64)",
            count=2,
        ),
    }
    plugins = ["claude/.claude-plugin/plugin.json", "codex/.codex-plugin/plugin.json",
               "copilot/plugin.json"]
    for plugin in plugins:
        path = "packaging/plugins/" + plugin
        declarations[path] = [json.loads(Path(path).read_text())["version"]]
    server = json.loads(Path("server.json").read_text())
    declarations["server.json"] = [server["version"]]
    for package in server["packages"]:
        declarations["server.json"].append(package["version"])
        url = f"/releases/download/v{release}/moult-{release}.mcpb"
        if not package["identifier"].endswith(url):
            errors.append(f"server.json: package URL must end with {url}")

    for path, entries in declarations.items():
        for entry in entries:
            values = entry if isinstance(entry, tuple) else (entry,)
            if any(value != release for value in values):
                errors.append(f"{path}: expected version {release}, found {', '.join(values)}")


def proofs(files, errors):
    # `admit` closes a goal without a proof in .antt. In Rattle it is a name.
    hatches = (
        r"\bdialect\s*\(\s*Rust\b|\bproved\s*=\s*False\b|"
        r"(?<![\w-])(?:axiom|postulate|{}sorry)(?![\w-])|"
        r"\bPrim\.Axiom\b|\baxioms\s*=\s*\[\s*[^\]\s]|"
        r"\b(?:skip_proofs?|unproved|no_proofs?)\b|"
        r"--define(?:=|\s+)checked=take\b|--output_groups(?:=|\s+)code\b"
    )
    in_code = re.compile(hatches.replace("{}", ""))
    in_proofs = re.compile(hatches.replace("{}", "admit|"))
    for path in files:
        if path.suffix not in {".rt", ".antt", ".bzl", ".bazel", ".bazelrc"} and path.name != ".bazelrc":
            continue
        source = path.read_text()
        # Keep line numbers while ignoring Rattle comments, strings and characters.
        # A character goes first: the quote in '"' begins no string.
        if path.suffix == ".rt":
            source = re.sub(r"""/\*[\s\S]*?\*/|//[^\n]*|'(?:\\[^\n]{1,9}?|[^'\\\n])'|\br(#*)"[\s\S]*?"\1|"(?:\\.|[^"\\])*\"""",
                            lambda match: "\n" * match[0].count("\n")
                            + (" " if match[0].startswith("/") else '""'), source)
        elif path.suffix == ".antt":
            source = re.sub(r"\(\*[\s\S]*?\*\)|--[^\n]*",
                            lambda match: "\n" * match[0].count("\n") + " ", source)
        for match in (in_proofs if path.suffix == ".antt" else in_code).finditer(source):
            line = source.count("\n", 0, match.start()) + 1
            errors.append(f"{path}:{line}: proof escape hatch: {match[0]}")


def binaries(files, errors):
    suffixes = {".o", ".obj", ".so", ".dylib", ".dll", ".a", ".exe",
                ".wasm", ".class", ".pyc", ".deb", ".rpm", ".mcpb", ".rlib",
                ".rti", ".object", ".zip", ".gz", ".xz", ".zst"}
    signatures = (
        b"\x7fELF", b"MZ", b"\x00asm", b"!<arch>\n", b"\xca\xfe\xba\xbe",
        b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",
        b"\xfe\xed\xfa\xce", b"\xca\xfe\xba\xbf", b"\xbe\xba\xfe\xca",
        b"\xbf\xba\xfe\xca", b"PK\x03\x04", b"\x1f\x8b",
    )
    for path in files:
        if path.is_symlink():
            continue
        with path.open("rb") as stream:
            head = stream.read(8)
        if path.suffix.lower() in suffixes or head.startswith(signatures):
            errors.append(f"{path}: compiled file or release archive")


def main():
    checks = {check.__name__: check for check in (syntax, links, version, proofs, binaries)}
    if len(sys.argv) != 2 or sys.argv[1] not in checks:
        sys.exit("usage: quick.py " + "|".join(checks))
    errors = []
    checks[sys.argv[1]](tracked_files(), errors)
    if errors:
        sys.exit("\n".join(errors))
    print(f"{sys.argv[1]}: passed")


if __name__ == "__main__":
    main()
