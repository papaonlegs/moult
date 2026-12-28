"""Compare hook latency with the same 1500-note store and inputs."""
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from history import confirm, run
from sessions import Session


def run_case(baseline, candidate, paired):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        git = root / "mill"
        run("git", "init", "-q", str(git))
        run("git", "-C", str(git), "remote", "add", "origin", "https://example.invalid/mill")
        os.environ["MOULT_DIR"] = str(root / "store")
        os.environ.pop("MOULT_SESSION", None)
        os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
        run(baseline, "init")
        confirm(baseline, "rule", "--trigger", "grind it", "Leave the granite wheel alone.")
        seed = Session(baseline, "fixture-seed", git)
        try:
            for start in range(0, 1499, 20):
                notes = [dict(kind="log", text=f"Bag {n} of rye is in the loft.") for n in range(start, min(start + 20, 1499))]
                seed.tool("moult_remember", **notes[0], more=notes[1:])
        finally:
            seed.close()

        server = Session(candidate, "fixture-benchmark", git) if paired else None
        hook_input = '{"session_id":"fixture-benchmark","tool_name":"Bash","tool_input":{"command":"grind it"}}'
        env = dict(os.environ, CLAUDE_CODE_SESSION_ID="fixture-benchmark") if paired else dict(os.environ)
        exceeded = []
        try:
            for event in ("start", "prompt", "compact", "tool"):
                times = [[], []]
                for turn in range(31):
                    for index in (range(2) if turn % 2 == 0 else range(1, -1, -1)):
                        binary = (baseline, candidate)[index]
                        began = time.perf_counter_ns()
                        subprocess.run([binary, "hook", event, "--as", "claude"], cwd=git, input=hook_input,
                                       text=True, env=env, stdout=subprocess.DEVNULL, check=True, timeout=5)
                        if turn:
                            times[index].append((time.perf_counter_ns() - began) / 1_000_000)
                old, new = map(statistics.median, times)
                delta = new - old
                print(f"{'paired' if paired else 'shared'} {event}: {old:.2f} -> {new:.2f} ms, delta {delta:+.2f} ms")
                if delta > 10:
                    exceeded.append(event)
        finally:
            if server is not None:
                server.close()
        return exceeded


if __name__ == "__main__":
    old, new = (str(Path(p).resolve()) for p in sys.argv[1:])
    missed = run_case(old, new, False) + run_case(old, new, True)
    if missed:
        raise SystemExit(f"Hook latency exceeded the 10 ms margin: {missed}")
