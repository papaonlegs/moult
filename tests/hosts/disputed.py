"""A search shows a disputed note behind the one that disputes it, by command and by tool."""
import os
from pathlib import Path
import re
import sys
import tempfile

from history import run
from sessions import Session, stored


def main(moult):
    with tempfile.TemporaryDirectory() as room:
        root = Path(room)
        os.environ["MOULT_DIR"] = str(root / "store")
        os.environ["MOULT_PROJECT"] = "mill"
        run(moult, "init")
        peers = {}
        for name in ("heron", "fox", "owl"):
            os.environ["MOULT_SESSION"] = name
            peers[name] = Session(moult, name, root)
        os.environ["MOULT_PROJECT"] = "brewery"
        os.environ["MOULT_SESSION"] = "wren"
        peers["wren"] = Session(moult, "wren", root)
        os.environ["MOULT_PROJECT"] = "mill"
        os.environ["MOULT_SESSION"] = "heron"
        try:
            def write(name, kind, text, **more):
                return stored(peers[name].tool("moult_remember", kind=kind, text=text, scope="project", **more))

            # Found in the order first, third, second: the second lacks a word of the query.
            first = write("heron", "fact", "The weir opens in the morning.")
            log = write("fox", "log", "The weir opens in the morning, said the board, and the boats were late once more.")
            second = write("fox", "fact", "The weir opens at noon.", disputes=[int(first)])
            third = write("owl", "fact", "The weir opens in the evening, and not in the morning, since the new keeper came to the lock.", disputes=[int(second)])
            status = write("owl", "status", "The weir opens in the morning or not: the keeper is asked.", key="weir")
            other = write("wren", "fact", "The weir opens in the morning.")
            # The command belongs to the session that was started last from here, so this one
            # ends. Outside a session's shell the command shows the other project's, too.
            peers.pop("wren").close()
            query = "weir opens morning"
            tool = re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query=query))
            command = re.findall(r"(?m)^#(\d+) ", run(moult, "search", query))
            assert tool == [one for one in command if one != other], (tool, command)
            assert other not in tool and {first, second, third, log, status} == set(tool), tool
            at = [tool.index(one) for one in (third, second, first)]
            assert at == sorted(at), (at, tool)
            # What the user said, as a session reported it, stays before the one that disputes it.
            # The one that disputes it quotes the user, too, or its trust alone would keep it
            # behind. The same pair with a fact in the place of the rule changes places.
            for words, kind in (("barges", "rule"), ("rafts", "fact")):
                told = write("heron", kind, f"The {words} wait at the lower lock.", quote="They wait at the lower lock.")
                doubt = write("fox", "fact", f"The {words} wait at the upper lock, and at the lower one only when the water is high.", disputes=[int(told)], quote="At the upper lock.")
                found = re.findall(r"(?m)^#(\d+) ", peers["owl"].tool("moult_search", query=f"{words} wait lower lock"))
                assert found[:2] == ([told, doubt] if kind == "rule" else [doubt, told]), (words, told, doubt, found)
            # Once the newest is withdrawn, the second stands before the first.
            peers["owl"].tool("moult_update", id=int(third), action="withdraw")
            tool = re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query=query))
            assert third not in tool and tool.index(second) < tool.index(first), tool
        finally:
            for peer in peers.values():
                peer.close()


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
