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
        finally:
            a.close()
            b.close()


if __name__ == "__main__":
    main(str(Path(sys.argv[1]).resolve()))
