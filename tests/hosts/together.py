"""The notes of one call are stored in one step, and it ends as if each had come alone."""
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile

from history import run
from sessions import Session

WORDS = "amber brass cedar dusty flint gravel hazel iron kiln ladder mill net oar pump quarry rope sluice tiller".split()
SEED = 11
CHANGED = "Notes that you were given have changed"


def state(moult, folder, count):
    """Every note as the program prints it, without its times."""
    out = []
    for number in range(1, count + 1):
        os.environ["MOULT_DIR"] = str(folder)
        out.append(re.sub(r" \d+(?:s|min)\b|recorded=\S+|closed=\S+", "", run(moult, "get", str(number))))
    return out


def ask(session, arguments):
    """What a call says, whether it is refused or not."""
    result = session.send("tools/call", dict(name="moult_remember", arguments=arguments))
    return "\n".join(part["text"] for part in result["content"])


def count(moult, folder):
    os.environ["MOULT_DIR"] = str(folder)
    return int(re.match(r"(\d+) notes", run(moult, "status"))[1])


def firsts(said):
    """What each note of a call got: its own first line, without its place in the call."""
    lines = [line for line in said.splitlines() if re.match(r"Remembered as #|#\d+ still holds|NOT STORED", line)]
    return [re.sub(r"^NOT STORED, note \d+ of this call: ", "NOT STORED: ", line) for line in lines]


def note(dice, top, calm):
    """Most are fine. Some replace, hold a key, are closed to this session or don't fit."""
    text = " ".join(dice.choices(WORDS, k=6)) + f" {dice.randrange(40)}"
    out = dict(kind=dice.choice(["fact", "fact", "decision", "status", "promise"]), text=text)
    turn = dice.randrange(14)
    if calm and (turn in (5, 6, 7, 8) or turn < 3 and out["kind"] == "promise"):
        # One that is refused or was stored before sends its whole call one by one.
        return out
    if turn < 3:
        out["key"] = dice.choice(["gate/port", "mill/holder", "pump/state"])
    elif turn == 3 and top:
        out["replaces"] = [dice.randrange(1, top + 1)]
    elif turn == 4 and top:
        out["disputes"] = [dice.randrange(1, top + 1)]
    elif turn == 5:
        out["replaces"] = [9999]
    elif turn == 6:
        out["kind"] = "nonsense"
    elif turn == 7:
        out["text"] = "The pump stands still."
        out["kind"] = "fact"
    elif turn == 8:
        out["text"] += " password = hunter2-Xk93jfQ0aLm"
    return out


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room)
        os.environ["MOULT_PROJECT"] = "mill"
        os.environ["MOULT_SESSION"] = "heron"
        sessions = []
        for name in ("one", "many"):
            os.environ["MOULT_DIR"] = str(root / name)
            run(moult, "init")
            sessions.append(Session(moult, "heron", root))
        one, many = sessions
        try:
            dice = random.Random(SEED)
            top = mixed = whole = 0
            for _ in range(60):
                calm = dice.randrange(2) == 0
                call = [note(dice, top, calm) for _ in range(dice.randrange(2, 21))]
                if call[0]["kind"] == "nonsense":
                    # The first one's fields are checked with the call itself.
                    call[0]["kind"] = "fact"
                alone, warned = [], False
                for each in call:
                    said = ask(one, each)
                    warned = warned or CHANGED in said
                    alone += firsts(said) or ["NOT STORED: " + said.splitlines()[0]]
                said = ask(many, dict(call[0], more=call[1:]))
                before = "still holds" in said or "The earlier #" in said
                # Nobody is warned of what the call itself did.
                assert (CHANGED in said) == warned, said
                said = firsts(said)
                assert len(said) == len(call), said
                for mine, other in zip(alone, said):
                    # Why a field doesn't fit is said in other words for a note inside a call.
                    if not (mine.startswith("NOT STORED") and other.startswith("NOT STORED") and "nonsense" in str(call)):
                        assert mine == other, (mine, other)
                refused = sum(line.startswith("NOT STORED") for line in said)
                mixed += 0 < refused < len(call)
                # Only these can have gone in one step.
                whole += refused == 0 and not before
                top = count(moult, root / "one")
            assert mixed > 20 and whole > 20, (mixed, whole)
            assert count(moult, root / "many") == top
            assert state(moult, root / "one", top) == state(moult, root / "many", top)

            # A new note that stands twice in one call is stored once.
            oars = dict(kind="fact", text="The oars lie in the loft over the boats.")
            call = [oars, dict(kind="log", text="Carried the oars up."), dict(oars)]
            alone = [firsts(ask(one, each))[0] for each in call]
            said = firsts(ask(many, dict(call[0], more=call[1:])))
            assert said == alone and said[2].startswith(f"#{top + 1} still holds"), (said, alone)
            top += 2
            assert count(moult, root / "many") == count(moult, root / "one") == top

            # A later note of a call takes the place of an earlier one. Nobody is warned of that.
            call = [dict(kind="fact", text=f"The oars hang on rack {at}.", key="oars/rack") for at in (3, 5)]
            alone = [firsts(ask(one, each))[0] for each in call]
            said = ask(many, dict(call[0], more=call[1:]))
            assert firsts(said) == alone and alone[1].endswith(f"replaces #{top + 1}"), (said, alone)
            assert CHANGED not in said and CHANGED not in many.tool("moult_search", query="oars"), said
            top += 2

            # A note that was stored before stands in a call behind one that disputes it, or
            # behind one that replaces the one that did. What its writer is told depends on that.
            for number in (0, 1):
                oak = dict(kind="fact", text=f"The mill wheel {number} is made of oak.")
                elm = dict(kind="fact", text=f"Somebody painted wheel {number} like elm.", disputes=[top + 1])
                back = dict(kind="fact", text=f"Nobody has looked at wheel {number} yet.", replaces=[top + 2])
                for call in ([oak], [elm, oak]) if number == 0 else ([oak], [elm], [back, oak]):
                    alone = [firsts(ask(one, each))[0] for each in call]
                    said = ask(many, dict(call[0], more=call[1:]) if call[1:] else call[0])
                    assert firsts(said) == alone, (said, alone)
                # The dispute stands in the first round. In the second it went with its note.
                told = ("was disputed", "still holds")
                assert told[number] in said and told[1 - number] not in said, said
                top = count(moult, root / "one")
                assert count(moult, root / "many") == top

            # A cut anywhere inside the step: all of its notes are there, or none.
            log = root / "many" / "store.log"
            before = log.stat().st_size
            call = [dict(kind="fact", text=f"The {word} gate has the number {at}.") for at, word in enumerate(WORDS)]
            said = ask(many, dict(call[0], more=call[1:]))
            assert said.count("Remembered as #") == len(call), said
            # What comes later in the call isn't named to a note as one that it may replace.
            at = 0
            for line in said.splitlines():
                stored = re.match(r"Remembered as #(\d+)", line)
                named = re.match(r"#(\d+) ", line)
                if stored:
                    at = int(stored[1])
                elif named:
                    assert int(named[1]) < at, said
            assert "Much like it" in said, said
            size = log.stat().st_size
            seen = set()
            for cut in sorted({before, size, *(before + (size - before) * part // 24 for part in range(24)), size - 1}):
                copy = root / "copy"
                shutil.copytree(root / "many", copy)
                os.truncate(copy / "store.log", cut)
                seen.add(count(moult, copy))
                shutil.rmtree(copy)
            assert seen == {top, top + len(call)}, seen
        finally:
            for session in sessions:
                session.close()


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
