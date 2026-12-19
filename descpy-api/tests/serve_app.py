"""Run the sidecar with uvicorn for tests that need a real server.

Usage: serve_app.py <host> <port> <folder>. The server stops as on Ctrl+C once a `stop` file
appears in the folder: a console event can't reach a test's child process on Windows.
"""

import signal
import sys
import threading
import time
from pathlib import Path

import uvicorn

from descpy_api.main import app

POLL_SECONDS = 0.02

host, port, folder = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])


def stop_when_asked() -> None:
    while not (folder / "stop").exists():
        time.sleep(POLL_SECONDS)
    # Python runs the handler in the main thread, as for a real Ctrl+C.
    signal.raise_signal(signal.SIGINT)


threading.Thread(target=stop_when_asked, daemon=True).start()
uvicorn.run(app, host=host, port=port, log_level="warning")
