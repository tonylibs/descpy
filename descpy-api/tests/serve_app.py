"""Run the sidecar with uvicorn for tests that need a real server.

Usage: serve_app.py <host> <port> <folder>. The server stops as on Ctrl+C once a `stop` file
appears in the folder: a console event can't reach a test's child process on Windows. While a
`fail_socket_shutdown` file is there, `socket.shutdown()` fails as it can on Windows after a
client reset its connection. A real reset makes it fail only now and then. The adb server is the
test's fake one.
"""

import errno
import signal
import socket
import sys
import threading
import time
from pathlib import Path

from fake_adb_server import HOST

from descpy_api import entrypoint
from descpy_api.infrastructure.adb import server as adb_server

POLL_SECONDS = 0.02

host, port, folder = sys.argv[1], sys.argv[2], Path(sys.argv[3])
shut_down_socket = socket.socket.shutdown


def stop_when_asked() -> None:
    while not (folder / "stop").exists():
        time.sleep(POLL_SECONDS)
    # Python runs the handler in the main thread, as for a real Ctrl+C.
    signal.raise_signal(signal.SIGINT)


def shut_down_or_fail(sock: socket.socket, how: int) -> None:
    if (folder / "fail_socket_shutdown").exists():
        raise ConnectionResetError(errno.ECONNRESET, "reset by the client")
    shut_down_socket(sock, how)


socket.socket.shutdown = shut_down_or_fail
adb_server.HOST = HOST
threading.Thread(target=stop_when_asked, daemon=True).start()
entrypoint.main(["--host", host, "--port", port])
