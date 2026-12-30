"""Measure Moult in a disposable Linux store, without a model."""

import argparse
from collections import defaultdict
from datetime import date, datetime, timezone
import errno
import json
import os
from pathlib import Path
import pty
import re
import select
from statistics import median
import subprocess
import tempfile
from time import monotonic, perf_counter_ns

from make import SIZES, make

HEADER = re.compile(rb"^#(\d+) (\S+) (?:agent|reported|user|outside)\b(.*)$", re.M)
MARKS = (b"[may be out of date,", b"[history]", b"[replaced by", b"[withdrawn]",
         b"[expired]", b"[gone from its file]", b"[disputed by", b"questioned by", b"[archived]")
MCP_START = (
    dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18",
         capabilities={}, clientInfo=dict(name="crowd", version="1"))),
    dict(method="notifications/initialized"),
)


def terminal(command, env):
    """Answer the displayed confirmation for this run's synthetic store only."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(command[0], command, env)
    transcript = bytearray()
    deadline = monotonic() + 120
    replied = False
    complete = False
    try:
        while select.select([fd], [], [], max(0, deadline - monotonic()))[0]:
            try:
                chunk = os.read(fd, 65536)
            except OSError as why:
                if why.errno != errno.EIO:
                    raise
                break
            if not chunk:
                break
            transcript.extend(chunk)
            if transcript.endswith(b"Enter shows the next one: "):
                os.write(fd, b"\n")
            prompt = re.search(rb"Type (\d{4}) to agree: ", transcript)
            if prompt and not replied:
                os.write(fd, prompt[1] + b"\n")
                replied = True
        else:
            raise TimeoutError(command)
        complete = True
    finally:
        os.close(fd)
        if not complete:
            os.kill(pid, 9)
        _, status = os.waitpid(pid, 0)
    if status or not replied:
        raise RuntimeError(transcript.decode(errors="replace"))


def measured(command, env, payload=b""):
    # GNU time waits for the measured executable from a small launcher.
    # Waiting in Python can inherit Python's pre-exec RSS high-water mark.
    with tempfile.NamedTemporaryFile() as stats:
        start = perf_counter_ns()
        child = subprocess.run(
            ["/usr/bin/time", "-f", "%M", "-o", stats.name, *command],
            env=env, input=payload, capture_output=True, timeout=90)
        elapsed = (perf_counter_ns() - start) / 1e6
        if child.returncode:
            raise RuntimeError(f"{command}: {child.stdout!r} {child.stderr!r}")
        return child.stdout, child.stderr, elapsed, int(stats.read())


def briefing(query):
    messages = (*MCP_START, dict(id=2, method="tools/call",
                params=dict(name="moult_context", arguments=dict(task=query))))
    return b"".join((json.dumps(dict(jsonrpc="2.0", **m)) + "\n").encode()
                    for m in messages)


def briefing_text(stdout):
    for line in stdout.splitlines():
        message = json.loads(line)
        if message.get("id") == 2:
            result = message.get("result", {})
            if "content" in result and not result.get("isError"):
                return "\n".join(block["text"] for block in result["content"]).encode()
            raise RuntimeError(message)
    raise RuntimeError(f"No briefing response: {stdout!r}")


def records(answer):
    # Note headings are outside the fences. References in counts and note text
    # do not belong to the ranked result set.
    inside = False
    for line in answer.splitlines():
        if line.startswith(b"```"):
            inside = not inside
        elif not inside and (match := HEADER.match(line)):
            yield int(match[1]), any(mark in match[3] for mark in MARKS)


def ranking(answer, question):
    rows = list(records(answer))
    ids = [note_id for note_id, _ in rows]
    target = question["current"]
    old = set(question["outdated"])
    rank = ids.index(target) + 1 if target in ids else None
    return dict(rank=rank,
                old_ahead=any(note_id in old for note_id in ids[:rank - 1 if rank else len(ids)]),
                old_unmarked=any(note_id in old and not marked for note_id, marked in rows),
                ids=ids)


def run(program, size, split, root, day, seed):
    questions = make(root / "export", size, day, seed)
    store = root / "store"
    home = root / "home"
    home.mkdir()
    env = {key: value for key, value in os.environ.items() if not key.startswith("MOULT_")}
    env.update(HOME=str(home), XDG_DATA_HOME=str(home / "data"), MOULT_DIR=str(store))
    base = [str(program)]
    terminal([*base, "restore", str(root / "export"), "--dir", str(store)], env)
    measured([*base, "check", "--dir", str(store)], env)
    samples = []

    def call(name, args, payload=b"", question=None):
        out, err, ms, rss = measured([*base, *args, "--dir", str(store)], env, payload)
        if name == "context":
            out = briefing_text(out)
        row = dict(command=name, bytes=len(out), stderr_bytes=len(err), ms=ms, rss_kib=rss)
        if question is not None:
            row.update(query=question["query"], phrasing=question["phrasing"],
                       split=question["split"], linked=question["linked"])
            if name in ("search", "context"):
                row.update(ranking(out, question))
            if name == "get" and question["current"] not in dict(records(out)):
                raise RuntimeError(f"Get did not show requested note: {out!r}")
        samples.append(row)
        return out

    last_by_session = {}
    for question in questions:
        if split != "all" and question["split"] != split:
            continue
        session = question["session"]
        env.update(MOULT_PROJECT=question["project"], MOULT_SESSION=session)
        last_by_session[session] = question["project"]
        start = call("start", ["hook", "start"], question=question)
        if b"moult" not in start.lower() or b"MOULT: NO STORE" in start:
            raise RuntimeError(f"Start hook did not deliver a briefing: {start!r}")
        call("prompt", ["hook", "prompt"], question=question)
        query = question["query"]
        call("search", ["search", query], question=question)
        call("context", ["mcp"], briefing(query), question)
        call("get", ["get", str(question["current"])], question=question)

    # Also measure a prompt after a confirmed change, once per session.
    rule = "Keep the rehearsal worksheet beside the rollback record until the operator signs off."
    terminal([*base, "rule", rule, "--dir", str(store)], env)
    for session, project in last_by_session.items():
        env.update(MOULT_SESSION=session, MOULT_PROJECT=project)
        prompt = call("prompt-changed", ["hook", "prompt"])
        if rule.encode() not in prompt:
            raise RuntimeError(f"Changed prompt did not show the user's words: {prompt!r}")
    return samples


def table(samples):
    print("split/type           path      n   @1  @3  @5 @10 shown old-ahead old-unmarked")
    groups = defaultdict(list)
    for row in samples:
        if "rank" in row:
            groups[row["split"] + "/" + row["phrasing"], row["command"]].append(row)
    for (group, path), rows in sorted(groups.items()):
        ranks = [row["rank"] for row in rows if row["rank"] is not None]
        hits = [str(sum(rank <= k for rank in ranks)) if path == "search" else "-"
                for k in (1, 3, 5, 10)]
        print(f"{group:20} {path:8} {len(rows):3} "
              + " ".join(f"{hit:>3}" for hit in hits)
              + f" {len(ranks):5} {sum(row['old_ahead'] for row in rows):9}"
              + f" {sum(row['old_unmarked'] for row in rows):12}")
    print("\nMin/median/max per answer; wall milliseconds; peak RSS KiB (Linux)")
    print(f"{'command':17} {'n':>3} {'answer B':>19} {'stderr B':>15}"
          f" {'wall ms':>24} {'peak RSS KiB':>24}")
    for name in dict.fromkeys(row["command"] for row in samples):
        rows = [row for row in samples if row["command"] == name]
        cells = []
        for key in ("bytes", "stderr_bytes", "ms", "rss_kib"):
            values = [row[key] for row in rows]
            precision = ".2f" if key == "ms" else ".0f"
            cells.append("/".join(format(v, precision)
                                  for v in (min(values), median(values), max(values))))
        print(f"{name:17} {len(rows):3} {cells[0]:>19} {cells[1]:>15}"
              f" {cells[2]:>24} {cells[3]:>24}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("size", type=int, choices=SIZES)
    parser.add_argument("--split", choices=("all", "tune", "exam"), default="all")
    parser.add_argument("--day", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    parser.add_argument("--seed", type=int, default=43171)
    parser.add_argument("--json", type=Path, help="write every measured answer's metrics")
    args = parser.parse_args()
    program = args.program.resolve(strict=True)
    print(f"{args.size} notes, split {args.split}, seed {args.seed}, end {args.day}", flush=True)
    with tempfile.TemporaryDirectory(prefix="moult-crowd-") as folder:
        rows = run(program, args.size, args.split, Path(folder), args.day, args.seed)
    table(rows)
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
