#!/usr/bin/env python3
"""Compares what is public with the repository. It only reads, and needs no sign-in.

python3 tools/ci/published.py site INDEX_HTML    the site against its release and this checkout
python3 tools/ci/published.py release vX.Y.Z     a release's files against its tag, and install.sh
                                                 of this checkout against both; needs git's tags
python3 tools/ci/published.py mine               the same for the version that install.sh names; if
                                                 that one isn't public yet, it says so and ends well
python3 tools/ci/published.py mine --public      the same, and it has to be public, as on main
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


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def release(tag):
    version = tag.removeprefix("v")
    names = {kind: f"moult-{version}{end}" for kind, end in dict(linux="-linux-x86_64.tar.gz", mac="-macos-arm64.tar.gz", bundle=".mcpb", source=".tar.gz").items()}
    sums = sums_of(version)
    files = {kind: fetched(version, name) for kind, name in names.items()}
    check("SHA256SUMS names these four files", set(sums) == set(names.values()), sums)
    for kind, name in names.items():
        check(f"{name} has its checksum", sha256(files[kind]) == sums.get(name))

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
    before, now = at_tag("install.sh").splitlines(), (ROOT / "install.sh").read_text().splitlines()
    changed = [(old, new) for old, new in zip(before, now) if old != new]
    # Between two releases too: what the public line installs is what was released.
    check("install.sh differs from the tag in two checksums", len(before) == len(now) and [new for _, new in changed] == [
        f"    linux_sha256='{sums[names['linux']]}'", f"    mac_sha256='{sums[names['mac']]}'"], f"install.sh was changed since {tag}; any other change belongs with a new version. {changed}")
    check("install.sh names the version", f"version='{version}'" in "\n".join(now))


def mine(must):
    version = re.search(r"^    version='(\d+\.\d+\.\d+)'$", (ROOT / "install.sh").read_text(), re.M)[1]
    try:
        sums_of(version)
    except urllib.error.HTTPError as why:
        # Only this says that there is no such file. Anything else is a check that didn't run.
        if why.code != 404:
            raise
        if must:
            check(f"install.sh names a version that can be downloaded: {version}", False, why)
            return
        print(f"::warning::NOT COMPARED: there are no public files of {version} yet. This has to run again once there are.")
        sys.exit(0)
    release(f"v{version}")


if __name__ == "__main__":
    if sys.argv[1:] in (["mine"], ["mine", "--public"]):
        mine("--public" in sys.argv)
    elif len(sys.argv) == 3 and sys.argv[1] in ("site", "release"):
        (site if sys.argv[1] == "site" else release)(sys.argv[2])
    else:
        sys.exit(__doc__)
    print("FAILED" if bad else "PASS")
    sys.exit(1 if bad else 0)
