"""A search shows a disputed note behind the one that disputes it, by command and by tool."""
import os
from pathlib import Path
import re
import sys
import tempfile

from history import confirm, run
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
            # A short list is the beginning of the long one, also where the one that disputes
            # stood behind its end: a limit of 1 to 5, and that one just outside.
            for limit in range(1, 6):
                word = ("mast", "keel", "rudder", "anchor", "tiller")[limit - 1]
                crowd = [write("fox", "fact", f"The {word} {word} {word}, number {number}.") for number in range(limit - 1)]
                old = write("heron", "fact", f"The {word} {word} is oak.")
                new = write("owl", "fact", f"Somebody who came by on the towpath last week says that the {word} is made of elm, and not of oak at all.", disputes=[int(old)])
                shown = lambda most: re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query=word, limit=most))
                long = shown(20)
                assert sorted(long) == sorted([*crowd, old, new]) and long[-2:] == [new, old], (limit, crowd, old, new, long)
                for most in range(1, limit + 2):
                    assert shown(most) == long[:most], (limit, most, long, shown(most))
                    assert re.findall(r"(?m)^#(\d+) ", run(moult, "search", word, "--limit", str(most))) == long[:most], (limit, most)
            # A disputed state falls behind, but not if a log of the user's fits the search.
            old = write("heron", "status", "The pontoon is open.", key="pontoon")
            new = write("owl", "fact", "Somebody at the quay said of the pontoon that it was shut last week and hasn't been open since.", disputes=[int(old)])
            log = write("heron", "log", "The pontoon was painted today, and the boats had to wait.")
            shown = lambda most: re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query="pontoon", limit=most))
            assert shown(1) == [new] and shown(2) == [new, old] and set(shown(9)) == {new, old, log}, (old, new, log, shown(9))
            confirm(moult, "confirm", log)
            # It is the user's under a number of its own.
            long = shown(9)
            assert shown(1) == [old] == long[:1] and len(long) == 3 and new in long and log not in long, (old, new, log, long)
            assert all(shown(most) == long[:most] for most in (1, 2, 3)), long
            # That state can stand behind the limit, too: it comes forward for the fact that it
            # disputes, and what disputes the state doesn't come before it.
            # Its key doesn't have the word, or it would be the first hit by itself.
            old = write("heron", "fact", "The gunwale gunwale is oak.")
            state = write("owl", "status", "Since the repair in the spring the gunwale is elm, as the keeper told everybody at the quay.", key="hull/wood", disputes=[int(old)])
            new = write("fox", "fact", "Whoever looks at the gunwale from the towpath in the evening can see that it was made of steel all along.", disputes=[int(state)])
            shown = lambda most: re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query="gunwale", limit=most))
            assert shown(1) == [new] and shown(3) == [new, state, old], (old, state, new, shown(9))
            confirm(moult, "confirm", write("heron", "log", "The gunwale was painted today, and after that all the boats had to wait until the evening."))
            long = shown(9)
            assert len(long) == 4 and long.index(state) < long.index(old) and long[0] == state, (old, state, new, long)
            assert all(shown(most) == long[:most] for most in (1, 2, 3, 4)), (long, shown(1), shown(2), shown(3))
            # The tool looks for one more than it shows, the command for just as many.
            for most in (1, 2, 3, 4):
                command = re.findall(r"(?m)^#(\d+) ", run(moult, "search", "gunwale", "--limit", str(most)))
                assert command == long[:most], (most, command, long)
            # Of a chain both stand behind the limit, and the newest comes first.
            old = write("heron", "fact", "The bollard bollard is iron.")
            new = write("owl", "fact", "Somebody at the quay said of the bollard that it is made of brass and was painted black.", disputes=[int(old)])
            last = write("fox", "fact", "The keeper, who has seen to these for thirty years and more, says that each bollard here is granite, whatever colour it has.", disputes=[int(new)])
            shown = lambda word, most, **more: re.findall(r"(?m)^#(\d+) ", peers["heron"].tool("moult_search", query=word, limit=most, **more))
            assert shown("bollard", 1) == [last] and shown("bollard", 9) == [last, new, old], shown("bollard", 9)
            # The user's words keep their place between the two, and in a short list too.
            old = write("heron", "fact", "The capstan capstan is oak.")
            said = write("heron", "rule", "Never grease the capstan on a Sunday.", quote="never grease the capstan on a Sunday")
            new = write("owl", "fact", "Somebody who came by on the towpath last week says that the capstan is made of elm, and not of oak at all.", disputes=[int(old)])
            long = shown("capstan", 9)
            assert long == [new, said, old] and shown("capstan", 2) == [new, said] and shown("capstan", 1) == [new], (old, said, new, long)
            # One that doesn't fit the search isn't brought in.
            old = write("heron", "fact", "The windlass windlass is oak.")
            new = write("owl", "decision", "Since last week we go by what was said on the towpath, that the windlass is made of elm and not of oak.", disputes=[int(old)])
            assert shown("windlass", 1) == [new] and shown("windlass", 1, kinds=["fact"]) == [old] and shown("windlass", 1, author="heron") == [old]
            assert shown("oak windlass oak", 9)[:2] == [new, old] and shown("windlass teak", 1) == [new]
            peers["owl"].tool("moult_update", id=int(new), action="withdraw")
            assert shown("windlass", 1) == [old] and shown("windlass", 9) == [old]
            # Nor is one that only its own session sees, unless the search asks for those.
            old = write("heron", "fact", "The hawser hawser is hemp.")
            new = stored(peers["owl"].tool("moult_remember", kind="fact", scope="session", disputes=[int(old)],
                                           text="Somebody at the quay said of the hawser that it is made of steel and was greased last week."))
            assert shown("hawser", 1) == [old] == shown("hawser", 9), shown("hawser", 9)
            assert shown("hawser", 1, everywhere=True) == [new] and shown("hawser", 9, everywhere=True) == [new, old]
            # Nor one from the archive.
            old = write("heron", "fact", "The fender fender is cork.")
            new = write("owl", "fact", "Somebody at the quay said of the fender that it is made of rubber and was changed last week.", disputes=[int(old)])
            assert shown("fender", 1) == [new]
            confirm(moult, "archive", new)
            assert shown("fender", 1) == [old] == shown("fender", 9) and shown("fender", 1, archived=True) == [new], shown("fender", 9)
            old = write("heron", "fact", "The gangway gangway is oak.")
            write("owl", "fact", "It was said on the towpath that this one is made of elm and not of oak.", disputes=[int(old)])
            assert shown("gangway", 1) == [old] == shown("gangway", 9), shown("gangway", 9)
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
