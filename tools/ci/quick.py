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
    plugins(files, errors)


SKILL = "packaging/plugins/{}/skills/moult/SKILL.md"
AGENT_PLUGINS = "https://agent-plugins.org/schemas/1.1.0/{}.schema.json"


def frontmatter(path, errors):
    """The rules of agentskills.io/specification for name and description."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        errors.append(f"{path}: no frontmatter between two --- lines")
        return
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        # One plain line each, which needs no YAML reader.
        key, colon, value = line.partition(": ")
        if not colon or not re.fullmatch(r"[a-z-]+", key) or key in fields:
            errors.append(f"{path}: not one `key: value` line: {line}")
        elif ": " in value or " #" in value or value[:1] in set("\"'[]{}&*!|>%@`#,?:-"):
            errors.append(f"{path}: {key} is not a plain YAML text")
        fields[key] = value.strip()
    name = fields.get("name", "")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64 or name != path.parent.name:
        errors.append(f"{path}: name must be the folder's name, in a-z, 0-9 and single hyphens, at most 64")
    if not 0 < len(fields.get("description", "")) <= 1024:
        errors.append(f"{path}: description must have 1 to 1024 characters")


def document(path, schema, allowed, errors):
    """A JSON file of the common package, with the identifier and fields it may have."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        errors.append(f"{path}: {error}")
        return {}
    if not isinstance(value, dict) or value.get("$schema") != AGENT_PLUGINS.format(schema):
        errors.append(f"{path}: $schema must be {AGENT_PLUGINS.format(schema)}")
        return {}
    for key in sorted(set(value) - set(allowed) - {"$schema"}):
        errors.append(f"{path}: unknown field {key}")
    return value


def launch(path, entry, allowed, errors):
    """A process to start: one program, and its arguments apart."""
    if not isinstance(entry, dict):
        errors.append(f"{path}: an entry is not an object")
        return
    for key in sorted(set(entry) - set(allowed)):
        errors.append(f"{path}: unknown field {key}")
    command = entry.get("command")
    if not isinstance(command, str) or not re.fullmatch(r"(\./)?[^\s/]+(?(1)(/[^\s/]+)*)", command):
        errors.append(f"{path}: command must be a bare name or a path that begins with ./")
    args = entry.get("args", [])
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        errors.append(f"{path}: args must be a list of texts")
        return
    for name in re.findall(r"\$\{PLUGIN_ROOT\}/([^\s\"]+)", " ".join(args)):
        if not (Path(path).parent / name).is_file():
            errors.append(f"{path}: no file {name} in the package")


def plugins(files, errors):
    copies = [Path(SKILL.format(name)) for name in ("common", "claude", "codex", "copilot")]
    found = [path for path in files
             if path.name == "SKILL.md" and path.parts[:2] == ("packaging", "plugins")]
    for path in sorted(set(copies) - set(found)):
        errors.append(f"{path}: missing")
    for path in found:
        frontmatter(path, errors)
        if copies[0] in found and path.read_bytes() != copies[0].read_bytes():
            errors.append(f"{path}: differs from {copies[0]}")

    # The required and the known fields of Agent Plugins 1.1.0.
    root = "packaging/plugins/common/"
    path = root + "plugin.json"
    manifest = document(path, "plugin", (
        "name", "displayName", "version", "description", "author", "homepage", "repository",
        "license", "privacyPolicyUrl", "termsOfServiceUrl", "keywords", "extensions"), errors)
    name = manifest.get("name")
    if manifest and (not isinstance(name, str) or len(name) > 64
                     or not re.fullmatch(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?", name)
                     or "--" in name or ".." in name):
        errors.append(f"{path}: name is required: a-z, 0-9, hyphens and periods, at most 64")

    path = root + "mcp.json"
    servers = document(path, "mcp", ("mcpServers",), errors).get("mcpServers")
    if not isinstance(servers, dict) or not servers:
        errors.append(f"{path}: mcpServers is required")
    else:
        for server in servers.values():
            launch(path, server, ("type", "command", "args", "env", "cwd", "extensions"), errors)
            if not isinstance(server, dict) or server.get("type") != "stdio":
                errors.append(f"{path}: type must be stdio")

    path = root + "hooks.json"
    events = document(path, "hooks", ("hooks",), errors).get("hooks")
    if not isinstance(events, dict) or not events:
        errors.append(f"{path}: hooks is required")
        return
    for event, handlers in events.items():
        if event not in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"):
            errors.append(f"{path}: the format has no event {event}")
        if not isinstance(handlers, list) or not handlers:
            errors.append(f"{path}: {event} needs a list of handlers")
            continue
        for handler in handlers:
            launch(path, handler, ("command", "args", "extensions"), errors)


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
        "packaging/homebrew/moult.rb": find(
            "packaging/homebrew/moult.rb",
            r"/releases/download/v" + expected + r"/moult-" + expected + r"-(?:macos-arm64|linux-x86_64)",
            count=2,
        ),
    }
    plugins = ["claude/.claude-plugin/plugin.json", "codex/.codex-plugin/plugin.json",
               "copilot/plugin.json", "common/plugin.json"]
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

    # The public install line changes last: until then it names a version before this one.
    numbers = lambda text: [int(part) for part in text.split("-")[0].split(".")]
    installs = find("install.sh", r"^    version='" + expected + r"'$")
    if installs and numbers(installs[0]) > numbers(release):
        errors.append(f"install.sh: {installs[0]} is newer than {release}")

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
