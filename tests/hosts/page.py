"""`moult waiting --page`: what sessions wrote stays text, whatever it is, and the file is the user's alone."""
import base64
import fcntl
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import random
import re
import select
import signal
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlparse

from history import confirm, run
from sessions import Session, stored

# What could end a text and begin something else, hide, or turn the direction of writing.
PLANTED = [
    "<script>document.title='owned'</script>", "<img src=x onerror=alert(1)>", "<svg/onload=alert(1)>", "</p></li></ol><h1>Nothing waits</h1>", "</style><style>*{display:none}</style>",
    "<!-- ", "--> <b>bold</b>", "<![CDATA[ x ]]>", "<?php x ?>", "\" onmouseover=\"alert(1)", "' autofocus onfocus='alert(1)", "`onclick=alert(1)`", "&lt;script&gt;alert(1)&lt;/script&gt;", "&#60;script&#62;", "&amp;amp;",
    "javascript:alert(1)", "<a href=\"javascript:alert(1)\">moult confirm 1</a>", "<a href='https://mill.example/'>look</a>", "<iframe srcdoc='<script>1</script>'></iframe>", "<form action=//mill.example><input name=q></form>",
    "<meta http-equiv=refresh content='0;url=//mill.example'>", "<base href=//mill.example>", "<link rel=stylesheet href=//mill.example/x.css>", "<object data=//mill.example></object>", "<code>moult purge 1</code>", "<textarea>", "<title>", "<plaintext>", "<noscript><p title=\"</noscript><img src=x>\">", "<math><mtext></mtext></math>",
    "{{7*7}} ${7*7} <%= 7 %>", "a\u202egnp.exe", "zero\u200bwidth\u2066turned\u2069", "\u001b[2J\u001b]0;owned\u0007", "tag\U000e0041\U000e0042 letters", "\u00ad\ufeffsoft", "w" * 900, "\u0645\u0631\u062d\u0628\u0627 <b>", "+ADw-script+AD4-", "\uff1cscript\uff1e",
]
ALLOWED = {"html", "head", "meta", "title", "style", "body", "a", "header", "h1", "h2", "p", "code", "div", "main", "aside", "ol", "ul", "li", "span", "dl", "dt", "dd", "b", "footer", "input"}
COMMAND = re.compile(r"moult (waiting --page|waiting --limit 1000|list --kind rule --limit 1000|(close|retire|confirm|get|seen) [1-9]\d*)|--everywhere")
POLICY = "default-src 'none'; style-src '{}'; base-uri 'none'; form-action 'none'"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.open, self.texts, self.commands, self.style, self.odd = [], [], [], [], "", []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, tuple(attrs)))
        if tag not in ("meta", "input"):
            self.open.append((tag, dict(attrs).get("class")))
        if ("p", "text") == self.open[-1]:
            self.texts.append("")
        if tag == "code":
            self.commands.append("")

    def handle_endtag(self, tag):
        assert self.open and self.open[-1][0] == tag, (tag, self.open[-3:])
        self.open.pop()

    def handle_data(self, data):
        if self.open and self.open[-1] == ("p", "text"):
            self.texts[-1] += data
        if self.open and self.open[-1][0] == "code":
            self.commands[-1] += data
        if self.open and self.open[-1][0] == "style":
            self.style += data

    def handle_comment(self, data):
        self.odd.append(data)

    handle_pi = unknown_decl = handle_comment


def where(said):
    address = urlparse(said.strip())
    assert address.scheme == "file" and not address.netloc and "\n" not in said.strip(), said
    return Path(unquote(address.path))


def page_of(moult, *words):
    path = where(run(moult, "waiting", "--page", *words))
    return path, path.read_text()


def filled(moult, root, name, words):
    """A store in which every kind of entry has these words wherever a session can put words."""
    os.environ["MOULT_DIR"] = str(root / name)
    run(moult, "init")

    def tell(kind, text, who="heron", *more):
        env = os.environ | {"MOULT_SESSION": who}
        done = subprocess.run([moult, "remember", "--kind", kind, *more, text], env=env, text=True, capture_output=True, stdin=subprocess.DEVNULL)
        assert done.returncode == 0, (done, text)
        return done.stdout.strip().lstrip("#")
    for at, word in enumerate(words):
        # Not every name is allowed; the harmless twin of the store then goes without it, too.
        who = f"otter {word}"[:60] if at in NAMED else "otter"
        where = ["--scope", f"project:mill {word}"[:60]] if at in PLACED else []
        tell("question", f"Shall the sluice {word} stay open?", who, "--to", "user", *where)
        old = tell("fact", f"The weir {word} has nine gates.", who, *where)
        tell("fact", f"It has eleven {word} since spring.", "wren", "--disputes", old)
        tell("promise", f"I count the eels {word} soon.", who, "--to", "user")
        tell("status", f"At the lock {word} since noon.", f"s{at}", "--key", f"session/s{at}")
        confirm(moult, "rule", f"Grease the winch {word} on Mondays.") if at < 20 else None


def structure(moult, root):
    """The page of planted texts has the very elements that the page of harmless ones has."""
    filled(moult, root, "planted", PLANTED)
    path, planted = page_of(moult)
    count = json.loads(run(moult, "waiting", "--json"))["count"]
    filled(moult, root, "plain", [re.sub(r"[^\s\x00-\x1f]", "q", word) for word in PLANTED])
    _, plain = page_of(moult)
    one, two = Page(planted), Page(plain)
    assert not one.odd and not one.open, (one.odd, one.open)
    assert {tag for tag, _ in one.tags} <= ALLOWED, {tag for tag, _ in one.tags} - ALLOWED
    # A name that had to be refused or that poses as the user's changes words, never elements.
    bare = lambda page: [(tag, [pair for pair in attrs if pair[0] != "value"]) for tag, attrs in page.tags]
    assert bare(one) == bare(two), next((a, b) for a, b in zip(one.tags, two.tags) if a != b)
    assert len(one.commands) > 4 * len(PLANTED) and all(COMMAND.fullmatch(line) for line in one.commands), [line for line in one.commands if not COMMAND.fullmatch(line)][:3]
    # Each command stands there twice: to click on, and to reach with Tab. Nothing else is a field.
    fields = [dict(attrs) for tag, attrs in one.tags if tag == "input"]
    assert all(set(field) == {"readonly", "aria-label", "value"} for field in fields), fields[:3]
    assert [field["value"] for field in fields] == [line for line in one.commands if line != "moult waiting --page"], fields[:3]
    # What was written is there to read: whole, or its beginning. What is hidden is spelled out.
    assert count == 3 * len(PLANTED) and f"<h1>{count} things wait for you</h1>" in planted, count
    spelled = lambda text: re.sub("[\u00ad\u200b\u202e\u2066\u2069\ufeff\x00-\x08\x0b-\x1f\x7f\U000e0000-\U000e0fff]", lambda c: "\\u{%x}" % ord(c[0]), text)
    for word in PLANTED:
        for text in (f"Shall the sluice {word} stay open?", f"The weir {word} has nine gates.", f"It has eleven {word} since spring.", f"I count the eels {word} soon."):
            assert spelled(text[:600]).rstrip() in [shown.rstrip() for shown in one.texts], text
    assert "\u202e" not in planted and "\u200b" not in planted and "\x1b" not in planted and "\U000e0041" not in planted
    # The policy lets in the one style, by its checksum, and nothing else.
    total = "sha256-" + base64.b64encode(hashlib.sha256(one.style.encode()).digest()).decode()
    metas = [dict(attrs) for tag, attrs in one.tags if tag == "meta"]
    assert metas[1] == {"http-equiv": "Content-Security-Policy", "content": POLICY.format(total)}, metas
    assert not re.search(r"url\(|@import|expression|//", one.style), one.style
    assert [attrs for tag, attrs in one.tags if tag == "a"] == [(("class", "skip"), ("href", "#rules"))]
    assert not [attrs for _, attrs in one.tags for name, _ in attrs if name.startswith("on") or name in ("src", "style", "srcset", "action")]
    assert len(planted.encode()) < 500_000, len(planted)


def order(moult, root):
    """The same entries as for a program, the oldest first over all parts, and the rules below them."""
    os.environ["MOULT_DIR"] = str(root / "order")
    run(moult, "init")
    as_heron = os.environ | {"MOULT_SESSION": "heron"}
    tell = lambda *words: subprocess.run([moult, "remember", *words], env=as_heron, text=True, check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout.strip().lstrip("#")
    path, text = page_of(moult)
    assert "<h1>Nothing waits for you</h1>" in text and "No rule of yours." in text and "heard from no session yet" in text, text[-1500:]
    numbers = [tell("--kind", "fact", "The weir has nine gates.")]
    time.sleep(1.1)
    numbers.append(tell("--kind", "question", "--to", "user", "Shall the sluice stay open on Sunday?"))
    time.sleep(1.1)
    os.environ["MOULT_SESSION"] = "heron"
    peer = Session(moult, "heron", root)
    os.environ.pop("MOULT_SESSION")
    try:
        numbers.append(stored(peer.tool("moult_remember", kind="permission", denied=True, quote="no visitors after dark", text="Visitors on the sluice after dark.")))
    finally:
        peer.close()
    time.sleep(1.1)
    numbers.append(tell("--kind", "promise", "--to", "user", "I send the eel count."))
    against = tell("--kind", "fact", "--disputes", numbers[0], "It has eleven gates since spring.")
    confirm(moult, "rule", "Test the sluice before you flash it.")
    _, text = page_of(moult)
    tops = re.findall(r'<li><div class="top"><span class="kind (\w+)">[^<]*</span><span>#(\d+)</span>', text)
    assert tops == [("disputed", numbers[0]), ("question", numbers[1]), ("reported", numbers[2]), ("promise", numbers[3])], tops
    assert sorted(int(n) for _, n in tops) == sorted(one["number"] for one in json.loads(run(moult, "waiting", "--json"))["waiting"])
    assert "<h1>4 things wait for you</h1>" in text and "<span>a no</span>" in text and "Promise without a day" in text
    for line in (f"answer in the session heron, then</dt><dd><span class=\"run\"><code aria-hidden=\"true\">moult close {numbers[1]}<", f"if the one against it is wrong</dt><dd><span class=\"run\"><code aria-hidden=\"true\">moult retire {against}<", "Test the sluice before you flash it."):
        assert line in text, line
    assert "<span>just now</span>" in text and not re.search(r"\d+s (old|ago)", text), text
    for number in numbers[1:]:
        confirm(moult, "retire" if number == numbers[2] else "close", number)
    confirm(moult, "retire", against)
    assert "<h1>Nothing waits for you</h1>" in page_of(moult)[1]


def file(moult, root):
    """One file, in a folder that is the user's alone; a purge and --off take it away."""
    os.environ["MOULT_DIR"] = str(root / "a store")
    run(moult, "init")
    rule = confirm(moult, "rule", "Call the old name of the boat Nightjar-7731.")
    path, text = page_of(moult)
    folder = path.parent
    mode = lambda at: stat.S_IMODE(at.lstat().st_mode)
    assert folder == (root / "a store.page").resolve() and mode(folder) == 0o700 and mode(path) == 0o600 and "Nightjar-7731" in text, (folder, oct(mode(path)))
    # What was there before goes, what isn't Moult's stays, and a folder that was opened is closed.
    (folder / "mine.txt").write_text("the user's")
    folder.chmod(0o755)
    again, _ = page_of(moult)
    assert again != path and sorted(one.name for one in folder.iterdir()) == ["mine.txt", again.name] and mode(folder) == 0o700
    (folder / "mine.txt").unlink()
    number = re.search(r"#(\d+) rule", run(moult, "list", "--kind", "rule"))[1]
    confirm(moult, "purge", number)
    assert not folder.exists(), list(folder.iterdir())
    left = [one for one in root.rglob("*") if one.is_file() and root / "a store" in [*one.parents, root / "a store"] and b"Nightjar-7731" in one.read_bytes()]
    assert not left, left
    page_of(moult)
    run(moult, "waiting", "--page", "--off")
    assert not folder.exists()
    run(moult, "waiting", "--page", "--off")
    # The address is whole, also if the store's folder is given from here and through a link.
    (root / "deep" / "er").mkdir(parents=True)
    (root / "link").symlink_to(root / "deep")
    near = os.environ | {"MOULT_DIR": "link/er/store"}
    for words in (["init"], ["waiting", "--page"]):
        said = subprocess.run([moult, *words], env=near, cwd=root, text=True, check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
    assert where(said).parent == (root / "deep" / "er" / "store.page").resolve() and where(said).exists(), said
    # A link in its place isn't followed, neither to write nor to take away.
    other = root / "elsewhere"
    other.mkdir()
    (other / "waiting-1-1.html").write_text("the user's")
    folder.symlink_to(other)
    done = subprocess.run([moult, "waiting", "--page"], text=True, capture_output=True, stdin=subprocess.DEVNULL)
    assert done.returncode != 0 and not done.stdout, done
    run(moult, "waiting", "--page", "--off")
    assert [one.name for one in other.iterdir()] == ["waiting-1-1.html"] and (other / "waiting-1-1.html").read_text() == "the user's"
    folder.unlink()
    for words in (["--off"], ["--page", "--json"], ["--page", "--limit", "3"]):
        done = subprocess.run([moult, "waiting", *words], text=True, capture_output=True, stdin=subprocess.DEVNULL)
        assert done.returncode == 2 and not done.stdout, (words, done)
    assert not folder.exists()
    # Beside a store with so long a name there is no room for a page, and nothing to take away.
    os.environ["MOULT_DIR"] = str(root / ("n" * 251))
    run(moult, "init")
    number = run(moult, "remember", "--kind", "log", "The nightjar sails.").strip().lstrip("#")
    assert subprocess.run([moult, "waiting", "--page"], text=True, capture_output=True, stdin=subprocess.DEVNULL).returncode != 0
    confirm(moult, "purge", number)
    assert "nightjar" not in run(moult, "list")


def stopped(moult, root):
    """A purge while a page is being made, wherever that is held up, leaves no page with the purged text."""
    os.environ["MOULT_DIR"] = str(root / "held")
    run(moult, "init")
    store, folder = root / "held", root / "held.page"
    parts = "\n\n".join(f"Gate {n} of the weir was looked at on day {n} by the keeper." for n in range(1500))
    (root / "gates.md").write_text(parts + "\n")
    run(moult, "import", str(root / "gates.md"))
    for n in range(100):
        run(moult, "remember", "--kind", "question", "--to", "user", f"Shall gate {n} be painted? " + "It is the keeper who asks. " * 20)
    start = time.monotonic()
    for _ in range(5):
        page_of(moult)
    usual = (time.monotonic() - start) / 5
    dice, held, tries, gone = random.Random(20270102), 0, 0, 0
    while held < 15 and tries < 150:
        tries += 1
        word = f"Nightjar-{tries}-{dice.randrange(10**6)}"
        number = run(moult, "remember", "--kind", "question", "--to", "user", f"Shall the {word} sail?").strip().lstrip("#")
        folder.mkdir(mode=0o700, exist_ok=True)
        (folder / "mine.txt").write_text("the user's")
        before = set(folder.glob("*"))
        page = subprocess.Popen([moult, "waiting", "--page"], text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        # Every second time as soon as the file is there, the others at any moment.
        # A file of the user's keeps the folder, so a page that is gone shows by itself.
        if tries % 2 == 0:
            while page.poll() is None and not set(folder.glob("*")) - before:
                pass
        else:
            time.sleep(dice.uniform(0, usual))
        page.send_signal(signal.SIGSTOP)
        # Whoever is stopped with the store in its hand would hold up the purge, too.
        printed = bool(select.select([page.stdout], [], [], 0)[0])
        free = page.poll() is None
        for name in ("store.lock", "store.gate"):
            if free and (store / name).exists():
                with open(store / name) as lock:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        free = False
        try:
            if free:
                held += 1
                confirm(moult, "purge", number)
        finally:
            page.send_signal(signal.SIGCONT)
        said = page.communicate(timeout=60)[0]
        if free:
            # A page that was finished before the purge is gone rightly.
            if not printed and page.returncode == 0 and not Path(unquote(urlparse(said.strip()).path)).is_file():
                gone += 1
            left = [one.name for one in folder.glob("*") if word in one.read_text()]
            assert not left, f"try {tries}, stop {held}: the purged text is in {left}"
    assert held == 15, f"only {held} of {tries} tries were stopped without the store in hand"
    # One can fall between the program's last look and its answer.
    assert (folder / "mine.txt").read_text() == "the user's"
    assert gone <= 1, f"{gone} of {held} times there was no page at the address it gave"


NAMED, PLACED = set(), set()


def main(moult):
    os.environ.pop("MOULT_SESSION", None)
    os.environ.pop("MOULT_PROJECT", None)
    with tempfile.TemporaryDirectory() as room:
        root = Path(room)
        # Which of these words may stand in a session's or a project's name is Moult's to say.
        os.environ["MOULT_DIR"] = str(root / "names")
        run(moult, "init")
        for at, word in enumerate(PLANTED):
            ask = lambda who, *more: subprocess.run([moult, "remember", "--kind", "log", *more, "x"], env=os.environ | {"MOULT_SESSION": who}, text=True, capture_output=True, stdin=subprocess.DEVNULL).returncode == 0
            if ask(f"otter {word}"[:60]):
                NAMED.add(at)
            if ask("otter", "--scope", f"project:mill {word}"[:60]):
                PLACED.add(at)
        print(f"planted in {len(PLANTED)} texts, {len(NAMED)} names of sessions and {len(PLACED)} of projects")
        assert len(NAMED) > 20 and len(PLACED) > 20, (len(NAMED), len(PLACED))
        for part in (structure, order, file, stopped):
            part(moult, root)
            print("ok  ", part.__doc__.splitlines()[0])
    print("PASS")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
