"""Exchange only public fixture keys between the two throwaway boxes."""
from pathlib import Path
import socket
import sys


def read_from(connection):
    chunks = bytearray()
    while piece := connection.recv(4096):
        chunks.extend(piece)
        if len(chunks) > 8192:
            raise ValueError("public test key is too long")
    if not chunks.startswith(b"ssh-ed25519 ") or chunks.count(b"\n") != 1:
        raise ValueError("expected one Ed25519 public key")
    return chunks


def main():
    role, here, there, port, own, received = sys.argv[1:]
    if role == "server":
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((here, int(port)))
            listener.listen(1)
            listener.settimeout(90)
            connection, peer = listener.accept()
            with connection:
                connection.settimeout(10)
                if peer[0] != there:
                    raise ValueError("unexpected fixture peer")
                Path(received).write_bytes(read_from(connection))
                connection.sendall(Path(own).read_bytes())
    else:
        import time

        for attempt in range(30):
            try:
                connection = socket.create_connection((there, int(port)), timeout=2, source_address=(here, 0))
            except OSError:
                if attempt == 29:
                    raise
                time.sleep(1)
            else:
                with connection:
                    connection.sendall(Path(own).read_bytes())
                    connection.shutdown(socket.SHUT_WR)
                    Path(received).write_bytes(read_from(connection))
                break


if __name__ == "__main__":
    main()
