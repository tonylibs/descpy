"""Stand-in for `adb track-devices -l`, driven by files that a test writes.

It writes each `<n>.msg` file of the given folder to stdout as soon as it appears, in
order. It ends when an `end` file appears, with the exit status written in it, and in
any case after a while, so that no test leaves it running.
"""

import os
import sys
import time
from pathlib import Path

LIFETIME_SECONDS = 30
POLL_SECONDS = 0.01

folder = Path(sys.argv[1])
# On Windows a .cmd file starts this script, and descpy stops that file's process.
(folder / "pid").write_text(str(os.getppid() if sys.platform == "win32" else os.getpid()))
out = sys.stdout.buffer
deadline = time.monotonic() + LIFETIME_SECONDS
sent = 0
while time.monotonic() < deadline:
    message = folder / f"{sent}.msg"
    if message.exists():
        out.write(message.read_bytes())
        out.flush()
        sent += 1
        continue
    end = folder / "end"
    if end.exists():
        sys.exit(int(end.read_text() or 0))
    time.sleep(POLL_SECONDS)
