"""rate.py MOULT fresh SECONDS | rate.py MOULT long TURNS: the suite's own steps (purge, a piece,
restore, no look at the store), counted, each leftover with the state of its page in the heap."""
import importlib.util, json, os, re, struct, sys, time
from collections import Counter
from pathlib import Path
spec = importlib.util.spec_from_file_location("suite", Path(__file__).with_name("http.py"))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
moult, mode, most = str(Path(sys.argv[1]).resolve()), sys.argv[2], int(sys.argv[3])
s.passed = lambda what: None
WAYS = ("purge", "a piece", "restore", "blind")
n = {w: dict(turns=0, after8=0, left=0, copies=0, unready=0) for w in WAYS}
state = dict(servers=0, broken=0, slowest=0.0, again=0)
places, kinds, now = Counter(), Counter(), {}


def heap(pid, at):
    """The page that this address is in: how full, whose, and on which list its block is."""
    with open(f"/proc/{pid}/mem", "rb", 0) as m:
        def words(a, k):
            m.seek(a); return struct.unpack(f"<{k}Q", m.read(8 * k))
        try:
            seg = at & ~(2 * 1024 * 1024 - 1)
            shift, size, pages, used, _, seg_owner = words(seg + 24, 6)
            if shift not in (16, 19, 21):
                return f"no page of the heap (shift {shift})", "other"
            p = seg + 128 + ((at - seg) >> shift) * 128
            _, _, free, taken, local, cut, _, _, owner, thread, start, block, room, bin = words(p, 14)
            m.seek(p + 112); flags = list(m.read(5))
            mine = start + (at - start) // block * block
            def chain(a, stop=0):
                out = []
                while a and a != stop and len(out) < 9000:
                    out.append(a); a = words(a, 1)[0]
                return out
            lists = dict(free=chain(free), local=chain(local), thread=chain(seg + thread % (1 << 19) // 4 * 16, seg) if thread % (1 << 19) // 4 else [])
            on = [k for k, v in lists.items() if mine in v]
            depth = lists[on[0]].index(mine) if on else -1
            out_now = taken if owner else thread // (1 << 19) % 8192
            text = (f"block {mine:#x} of {block}, page has {room}, cut {cut}, in use {out_now}, owner {owner}, flags full,in use,new,was_free,held {flags}, "
                    f"free/local/thread {[len(v) for v in lists.values()]}, on {on or 'no list'} at {depth}")
            if not flags[1]:
                return text, f"empty page that was handed back, in a segment of {'heap ' + str(seg_owner) if seg_owner else 'no heap'}"
            hidden = owner == 0 and out_now >= room - room // 16
            kind = ("nearly full page of an ended thread" if hidden else "page of an ended thread with room" if owner == 0 else "page of a running thread")
            return text, kind + (", free" if on else ", not on a list")
        except (OSError, struct.error, ValueError, ZeroDivisionError, OverflowError) as why:
            return f"unreadable: {why}", "unreadable"


def show(process, text, left):
    out = []
    for one in left:
        at = int(one.split()[0], 16)
        text_of, kind = heap(process.pid, at)
        out.append((at, re.sub(r"heap \d+", "a heap", kind)))
        print("    ", one[:330], "\n        ", kind, "|", text_of, flush=True)
    return out


def leaves(process, text, what):
    """Gone is what isn't found three times in a row; what is there after 35 seconds stayed."""
    began, clear, told, took = time.monotonic(), 0, False, 0.0
    while clear < 3 and time.monotonic() - began < 35:
        if s.in_memory(process, text):
            clear, took = 0, time.monotonic() - began
        else:
            clear += 1
        if not told and time.monotonic() - began > 8 and clear == 0:
            told = True
            n[now["way"]]["after8"] += 1
            print(f"after 8 s {now['way']}, turn {now['turn']}, {text}", flush=True)
            show(process, text, s.left_in(process, text))
        time.sleep(0.4)
    state["slowest"] = max(state["slowest"], round(took, 1))
    if clear >= 3:
        if told:
            print(f"gone after {took:.1f} s: {text}", flush=True)
        return True
    left = s.left_in(process, text)
    now["left"] = len(left)
    print(f"STAYED {now['way']}, turn {now['turn']}, {text}: {len(left)}", flush=True)
    for at, kind in show(process, text, left):
        places[f"{process.pid}:{at:#x}"] += 1
        kinds[kind] += 1
    return not left


def step(way, turn, moult, it, one, two, copy):
    now.update(way=way, turn=turn, left=0)
    n[way]["turns"] += 1
    try:
        s.blind(it, one, two, turn) if way == "blind" else s.forgets(moult, it, one, two, copy, way, turn)
    except AssertionError as why:
        word = f"zircon-x{turn}-marmalade-7731"
        n[way]["unready"] += 1
        print(f"UNREADY {way}, turn {turn}: {why!r}; found now: {word in it.tool(one, 'moult_search', dict(query='cellar word'))[1]}, in memory now: {s.in_memory(it.process, word)}", flush=True)
    n[way]["left"] += now["left"] > 0
    n[way]["copies"] += now["left"]


class Done(Exception):
    pass


def forgotten(moult, it, one, two, room):
    now.clear()
    copy = room / "before"
    s.run(moult, "backup", str(copy))
    state["servers"] += 1
    for turn in range(most if mode == "long" else 1):
        print(f"turn {turn} at {time.strftime('%H:%M:%S')}, server {it.process.pid}", flush=True)
        for way in WAYS:
            step(way, turn, moult, it, one, two, copy)
    raise Done


s.leaves, s.forgotten = leaves, forgotten
until = time.monotonic() + (most if mode == "fresh" else 0)
while True:
    for k in [k for k in os.environ if k.startswith("MOULT_")]:
        del os.environ[k]
    try:
        s.main(moult)
    except Done:
        pass
    except Exception as why:
        state["broken"] += 1
        print(f"BROKEN {type(why).__name__} {str(why)[:300]}", flush=True)
    if time.monotonic() >= until:
        break
state["again"] = sum(v > 1 for v in places.values())
print(json.dumps(dict(mode=mode, ways=n, kinds=kinds, **state)), flush=True)
