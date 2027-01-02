#!/usr/bin/env python3
"""Compares what is public with the repository. It only reads, and needs no sign-in.

python3 tools/ci/published.py site INDEX_HTML    the site against its release and this checkout
python3 tools/ci/published.py release vX.Y.Z     a release's files against its tag; needs git's tags
python3 tools/ci/published.py mine               install.sh of this checkout against the public files
                                                 of the version that it names, and those as above
python3 tools/ci/published.py line BRANCH        the last commit's install.sh against BRANCH's: the
                                                 same but for the version and its two checksums
"""
import hashlib, io, json, re, subprocess, sys, tarfile, urllib.error, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = "https://github.com/papaonlegs/moult"
bad = 0


def check(what, good, seen=""):
    global bad
    print(("ok   " if good else "FAIL ") + what + ("" if good else f"\n     {str(seen)[:600]}"))
    bad += not good


def fetched(version, name):
    with urllib.request.urlopen(f"{REPO}/releases/download/v{version}/{name}", timeout=60) as answer:
        return answer.read()


def sums_of(version):
    lines = fetched(version, "SHA256SUMS").decode().splitlines()
    return {name: sum_ for sum_, name in (line.split() for line in lines)}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def plain(name):
    return " ".join(re.sub(r"[(),]", " ", re.sub(r"<[^>]*>", "", name)).split())


def site(path):
    page = Path(path).read_text()
    head = re.search(r"Get Moult (\d+\.\d+\.\d+)<", page)
    check("the button names a version", head)
    if not head:
        return
    version = head[1]
    # The programs of other makers were tested with a version that stays as it was.
    rest = re.sub(r"with Moult \d+\.\d+\.\d+ and one model", "", page)
    named = re.findall(r"(?:Moult |Version |/v|moult-|name = \"moult\", version = \")(\d+\.\d+\.\d+)", rest)
    check(f"every place names {version}", len(named) >= 9 and set(named) == {version}, named)
    sums = sums_of(version)
    listed = re.findall(r'<a href="([^"]*/releases/download/[^"]*)">.*?</a> \(([\d.]+) MB\).*?<code>([0-9a-f]{64})</code>', page)
    check("three downloads with size and checksum", len(listed) == 3, listed)
    for link, size, sum_ in listed:
        name = link.rsplit("/", 1)[-1]
        data = fetched(version, name)
        check(f"{name}: link, size and checksum", link == f"{REPO}/releases/download/v{version}/{name}" and sum_ == sums.get(name) == sha256(data) and size == f"{len(data) / 2**20:.1f}", (link, size, len(data), sum_))
    for link in sorted(set(re.findall(re.escape(REPO) + r"/blob/main/([^\"#]+)", page))):
        check(f"{link} is in the repository", (ROOT / link).is_file())
    readme = (ROOT / "README.md").read_text().split("## Tested with")[1]
    for title, mark in (("Programs", "tested-programs"), ("Models", "tested-models")):
        wanted = re.search(rf"- \*\*{title}:\*\* (.*?)(?=\n- |\n\n)", readme, re.S)[1]
        # A comma inside of brackets parts no names.
        wanted = [plain(name) for name in re.split(r",\s+(?![^(]*\))", wanted)]
        block = re.search(rf'<ul class="names" aria-labelledby="{mark}">(.*?)</ul>', page, re.S)
        shown = [plain(name) for name in re.findall(r"<li>(.*?)</li>", block[1], re.S)] if block else []
        check(f"{title.lower()} under Tested with are the README's", shown == wanted, (shown, wanted))


PROGRAM = {"moult": 0o100755, "LICENSE": 0o100644, "README": 0o100644}
BUNDLE = {"manifest.json": 0o100644, "LICENSE": 0o100644, "server/linux-x86_64/moult": 0o100755, "server/macos-arm64/moult": 0o100755}


def packed(data):
    """What is in an archive, each with its kind and rights. Names that come twice, and anything
    that isn't a plain file of root's, are in it under a name that nobody expects."""
    found = {}
    if data[:2] == b"PK":
        entries = [(one.filename, one.external_attr >> 16) for one in zipfile.ZipFile(io.BytesIO(data)).infolist()]
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            entries = [(one.name if one.isfile() and (one.uid, one.gid) == (0, 0) else f"{one.name}, no plain file of root's", 0o100000 | one.mode) for one in archive]
    for name, mode in entries:
        found[f"{name}, twice" if name in found else name] = mode
    return found


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def unnamed(version, files, fetch):
    """From 0.7.3 on, each program's archive is there a second time under a name without the
    version, for the line of `moult update`: the same bytes."""
    if tuple(map(int, version.split("."))) < (0, 7, 3):
        return
    for kind, name in (("linux", "moult-linux-x86_64.tar.gz"), ("mac", "moult-macos-arm64.tar.gz")):
        check(f"{name} is the archive of {version}", fetch(version, name) == files[kind])


def release(tag):
    version = tag.removeprefix("v")
    names = {kind: f"moult-{version}{end}" for kind, end in dict(linux="-linux-x86_64.tar.gz", mac="-macos-arm64.tar.gz", bundle=".mcpb", source=".tar.gz").items()}
    sums = sums_of(version)
    files = {kind: fetched(version, name) for kind, name in names.items()}
    check("SHA256SUMS names these four files", set(sums) == set(names.values()), sums)
    for kind, name in names.items():
        check(f"{name} has its checksum", sha256(files[kind]) == sums.get(name))
        if kind != "source":
            there = packed(files[kind])
            check(f"{name} holds these files with these rights, and no other", there == (BUNDLE if kind == "bundle" else PROGRAM), there)

    unnamed(version, files, fetched)

    def from_tar(data):
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            return {one.name: archive.extractfile(one).read() for one in archive.getmembers() if one.isfile()}

    source = from_tar(git("archive", "--format=tar", f"--prefix=moult-{version}/", tag))
    check("the source archive is the tag", from_tar(files["source"]) == source)
    with zipfile.ZipFile(io.BytesIO(files["bundle"])) as bundle:
        inside = {name: bundle.read(name) for name in bundle.namelist()}
    for kind, name in (("linux", "server/linux-x86_64/moult"), ("mac", "server/macos-arm64/moult")):
        program = [data for path, data in from_tar(files[kind]).items() if path.rsplit("/", 1)[-1] == "moult"]
        check(f"the bundle's {name} is the archive's program", len(program) == 1 and program[0] == inside.get(name))
    check("the bundle names the version", json.loads(inside["manifest.json"])["version"] == version)

    at_tag = lambda path: git("show", f"{tag}:{path}").decode()
    server = json.loads(at_tag("server.json"))
    package = server["packages"][0]
    check("the tag's server.json names the version and its bundle", server["version"] == package["version"] == version and package["identifier"] == f"{REPO}/releases/download/v{version}/{names['bundle']}", server)
    for path in git("ls-tree", "-r", "--name-only", tag, "packaging/plugins").decode().split():
        if path.endswith("plugin.json"):
            check(f"{path} names the version", json.loads(at_tag(path))["version"] == version)


def installer(text):
    """The version that install.sh installs, if that is public with just these checksums."""
    found = [re.findall(rf"^ *{name}=(.*)$", text, re.M) for name in ("version", "linux_sha256", "mac_sha256")]
    check("install.sh has one version and two checksums", all(len(one) == 1 for one in found), found)
    if bad:
        return None
    version = found[0][0].strip("'")
    try:
        sums = sums_of(version)
    except urllib.error.HTTPError as why:
        # Only this says that there is no such file. Anything else ends this with an error.
        if why.code != 404:
            raise
        check(f"install.sh names a version that can be downloaded: {version}", False, why)
        return None
    public = [[f"'{one}'"] for one in (version, sums.get(f"moult-{version}-linux-x86_64.tar.gz"), sums.get(f"moult-{version}-macos-arm64.tar.gz"))]
    check(f"install.sh installs the public {version}, by its checksums", found == public, (found, public))
    return version


LINES = {b"version": rb"[0-9]+\.[0-9]+\.[0-9]+", b"linux_sha256": rb"[0-9a-f]{64}", b"mac_sha256": rb"[0-9a-f]{64}"}


def beside_its_lines(script):
    """install.sh without the three values. None if one of these lines isn't there just once in
    its plain form, as with a second version or something behind the value."""
    for name, value in LINES.items():
        script, count = re.subn(rb"(?m)^    %s='%s'$" % (name, value), b"    %s=" % name, script)
        if count != 1:
            return None
    return script


def same_but_its_lines(before, now):
    """Each is the file's kind and rights, as git has them, and its bytes."""
    rest = [beside_its_lines(script) for _, script in (before, now)]
    check("install.sh changed in its three lines at most", None not in rest and rest[0] == rest[1] and before[0] == now[0] == "100755",
          "install.sh changed outside its three lines: the reviewer reads this by hand and says so")


def line(branch):
    # A branch or a file that can't be read ends this with an error.
    there = [(git("ls-tree", at, "--", "install.sh").decode().partition(" ")[0], git("show", f"{at}:install.sh")) for at in (branch, "HEAD")]
    same_but_its_lines(*there)


def mine():
    version = installer((ROOT / "install.sh").read_text())
    if version:
        release(f"v{version}")


if __name__ == "__main__":
    if sys.argv[1:] == ["mine"]:
        mine()
    elif len(sys.argv) == 3 and sys.argv[1] in ("site", "release", "line"):
        {"site": site, "release": release, "line": line}[sys.argv[1]](sys.argv[2])
    else:
        sys.exit(__doc__)
    print("FAILED" if bad else "PASS")
    sys.exit(1 if bad else 0)
