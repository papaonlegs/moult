"""How often a purged text stays in the memory of `moult serve`, with nobody calling.

    python3 tests/hosts/left.py MOULT SECONDS

Goes through the steps of http.py up to its check of the memory again and again, and
follows each text for 42 seconds; the server looks for about 30. Prints where a copy
lies that is still there after 8 seconds, and at the end one line of JSON.
tools/ci/left.sh runs several beside each other and adds them up.
"""
import json
import re
import sys
import time
from pathlib import Path

import importlib.util

spec = importlib.util.spec_from_file_location("suite", Path(__file__).with_name("http.py"))
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


class Done(Exception):
    pass


counts = dict(runs=0, broken=0, purges=0, after8=0, stayed=0, slowest=0.0)


def follow(moult, it, one, two, room):
    copy = room / "before"
    suite.run(moult, "backup", str(copy))
    for turn in range(2):
        for how in ("purge", "a piece", "restore"):
            word = f"zircon-{how[0]}{turn}-marmalade-7731"
            wrong, text = it.tool(one, "moult_remember", dict(kind="fact", text=f"The cellar word is {word} for now."))
            assert wrong is False, text
            note = re.search(r"Remembered as #(\d+)", text)[1]
            for key in (one, two, one):
                assert word in it.tool(key, "moult_search", dict(query="cellar word"))[1]
            suite.take_away(moult, how, note, word, copy)
            began, told = time.monotonic(), False
            while suite.in_memory(it.process, word) and time.monotonic() - began < 42:
                if not told and time.monotonic() - began > 8:
                    told = True
                    print(f"after 8 seconds, {how}:", *suite.left_in(it.process, word), sep="\n     ", flush=True)
                time.sleep(0.3)
            took, left = time.monotonic() - began, suite.left_in(it.process, word)
            counts["purges"] += 1
            counts["after8"] += told
            counts["stayed"] += bool(left)
            counts["slowest"] = max(counts["slowest"], round(took, 1))
            if told:
                print("     it stayed:" if left else f"     gone after {took:.1f} seconds", *left, sep="\n     ", flush=True)
    raise Done


def main(moult, seconds):
    suite.forgotten, suite.passed = follow, lambda what: None
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        try:
            suite.main(moult)
        except Done:
            counts["runs"] += 1
        except Exception as why:
            counts["broken"] += 1
            print(f"another check failed: {type(why).__name__} {str(why)[:200]}", flush=True)
    print(json.dumps(counts), flush=True)


main(str(Path(sys.argv[1]).resolve()), float(sys.argv[2]))
