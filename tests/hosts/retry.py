"""An MCP retry only reuses an id while the matching note still holds."""
import os
from pathlib import Path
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

        os.environ["MOULT_SESSION"] = "a"
        a = Session(moult, "a", root)
        os.environ["MOULT_SESSION"] = "b"
        b = Session(moult, "b", root)
        others = []
        try:
            def write(session, **note):
                return session.tool("moult_remember", **note)

            port = dict(kind="status", text="The gate uses port 3000.", key="gate/port", open=True)
            first = stored(write(a, **port))
            held = write(a, **port)
            assert f"#{first}" in held and "still holds" in held, held
            second = stored(write(b, **dict(port, text="The gate uses port 4000.")))
            retry = write(a, **port)
            assert stored(retry) != first and f"#{first}" in retry and f"#{second}" in retry, retry
            assert "3000" in a.tool("moult_get", now="gate/port")

            fact = dict(kind="fact", text="The clay sheet is violet.")
            old = stored(write(a, **fact))
            a.tool("moult_update", id=int(old), action="withdraw")
            retry = write(a, **fact)
            assert stored(retry) != old and f"The earlier #{old} was withdrawn." in retry, retry

            old = stored(write(a, kind="fact", text="The spigot is lead."))
            write(b, kind="correction", text="The spigot is tin.", disputes=[int(old)])
            retry = write(a, kind="fact", text="The spigot is lead.")
            assert stored(retry) != old and f"The earlier #{old} was disputed." in retry, retry

            # A dispute that was withdrawn counts no more, and the note isn't stored twice.
            old = stored(write(a, kind="fact", text="The hopper is round."))
            wrong = stored(write(b, kind="correction", text="The hopper is square.", disputes=[int(old)]))
            b.tool("moult_update", id=int(wrong), action="withdraw")
            held = write(a, kind="fact", text="The hopper is round.")
            assert f"#{old} still holds" in held, held

            promise = dict(kind="promise", text="I will inventory the jars.")
            old = stored(write(a, **promise))
            a.tool("moult_update", id=int(old), action="close")
            retry = write(a, **promise)
            assert stored(retry) != old and f"The earlier #{old} was closed." in retry, retry

            batch = dict(kind="fact", text="The first spool is green.", more=[
                dict(kind="fact", text="The second spool is red."),
                dict(kind="fact", text="The third spool is azurite."),
            ])
            write(a, **batch)
            retry = write(a, **batch)
            assert retry.count("still holds") == 3, retry

            # A try is repeated by the process that made it. To another one of the same
            # session, at the same time or later, the note is a new one, and what it stores
            # in between doesn't hide the first one's.
            os.environ["MOULT_SESSION"] = "a"
            second = Session(moult, "a", root)
            others.append(second)
            for text in ("The winch is oak.", "The anvil is brass."):
                old = stored(write(a, kind="fact", text=text))
                new = stored(write(second, kind="fact", text=text))
                assert new != old, new
                for session, number in ((a, old), (second, new)):
                    held = write(session, kind="fact", text=text)
                    assert f"#{number} still holds" in held, held
            later = Session(moult, "a", root)
            others.append(later)
            new = write(later, kind="fact", text="The anvil is brass.")
            assert "earlier" not in new and "still holds" not in new, new

            # A power cut takes the last note out of the log: it is none any more, and the
            # note that gets its number is known again.
            log = root / "store" / "store.log"
            size = log.stat().st_size
            lost = stored(write(a, kind="fact", text="The ladle is pewter."))
            os.truncate(log, size)
            new = write(a, kind="fact", text="The trowel is bronze.")
            assert stored(new) == lost, new
            held = write(a, kind="fact", text="The trowel is bronze.")
            assert f"#{lost} still holds" in held, held
            new = write(a, kind="fact", text="The ladle is pewter.")
            assert "earlier" not in new and "still holds" not in new, new
        finally:
            for session in [a, b, *others]:
                session.close()


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
