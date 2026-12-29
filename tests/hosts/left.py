"""left.py MOULT SECONDS LABEL: the steps of the suite's `in_turn` and `forgotten`, again and again,
each leftover followed for 40 s with where it lies."""
import importlib.util, os, re, sys, tempfile, time
from pathlib import Path
here = Path(__file__).resolve().parent
sp = importlib.util.spec_from_file_location("suite", here / "http.py"); h = importlib.util.module_from_spec(sp); sp.loader.exec_module(h)
moult, until, label = str(Path(sys.argv[1]).resolve()), time.monotonic() + float(sys.argv[2]), sys.argv[3]
h.passed = lambda what: None
def where(pid, word):
    out = []
    with open(f"/proc/{pid}/mem", "rb", 0) as m:
        for l in Path(f"/proc/{pid}/maps").read_text().splitlines():
            f = l.split(); a, b = (int(x, 16) for x in f[0].split("-"))
            if not f[1].startswith("rw"): continue
            try: m.seek(a); d = m.read(b - a)
            except (OSError, ValueError): continue
            i = d.find(word)
            while i >= 0:
                p = (a + i) & ~4095; page = d[max(0, p - a):p - a + 4096]
                out.append(f"at {a+i:#x} region {f[0]} {(b-a)//1024}K {' '.join(f[5:])} | in 2M block +{(a+i)%(2<<20):#x} | page: {page.count(0xA5)} x A5, {page.count(0)} x 00 | {d[max(0,i-90):i+len(word)+70]!r}")
                i = d.find(word, i + 1)
    return out
n = {}
class Done(Exception): pass
runs = 0
def followed(moult, it, one, two, room):
    copy = room / "before"; h.run(moult, "backup", str(copy))
    for turn in range(2):
        for how in ("purge", "a piece", "restore"):
            word = f"zircon-{how[0]}{turn}-marmalade-7731"
            wrong, text = it.tool(one, "moult_remember", dict(kind="fact", text=f"The cellar word is {word} for now.")); assert wrong is False, text
            note = re.search(r"Remembered as #(\d+)", text)[1]
            for key in (one, two, one): assert word in it.tool(key, "moult_search", dict(query="cellar word"))[1]
            if how == "purge": h.confirm(moult, "purge", note)
            elif how == "a piece": h.confirm(moult, "purge", note, "--text", word)
            else: h.confirm(moult, "restore", str(copy))
            t0, told = time.monotonic(), False
            while (left := h.in_memory(it.process, word)) and time.monotonic() - t0 < 42:
                if not told and time.monotonic() - t0 > 8:
                    told = True; print(f"{label} LEFT {how} turn {turn} after 8 s: {left}", *where(it.process.pid, word.encode()), sep="\n   ", flush=True)
                time.sleep(0.3)
            took = time.monotonic() - t0; n.setdefault(f"{how} {turn}", []).append(took if not left else 99)
            if told: print(f"{label}   {'STAYED' if left else 'gone after %.1f s' % took}", *(where(it.process.pid, word.encode()) if left else []), sep="\n   ", flush=True)
    raise Done
h.forgotten = followed
while time.monotonic() < until:
    for k in [k for k in os.environ if k.startswith("MOULT_")]: del os.environ[k]
    try: h.main(moult)
    except Done: runs += 1
    except Exception as why: print(f"{label} OTHER {type(why).__name__} {str(why)[:200]}", flush=True)
print(f"{label} whole runs {runs}", flush=True)
for how, all in n.items():
    print(f"{label} SUM {how}: {len(all)} times, slowest {max(all):.1f} s, over 8 s {sum(x > 8 for x in all)}, stayed {sum(x == 99 for x in all)}", flush=True)
