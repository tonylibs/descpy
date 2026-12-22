"""Start an owned process with a child, and a launched one, then wait to be killed.

Usage: owning_sidecar.py <folder>. Each process writes its PID to a file named after it.
"""

import asyncio
import sys
import time
from pathlib import Path

from descpy_api.infrastructure.core.process_runner import ProcessRunner

SECONDS = 60
WRITE_PID = "import os, sys, time; print(os.getpid(), file=open(sys.argv[1], 'w'), flush=True)"
WAIT = f"{WRITE_PID}; time.sleep({SECONDS})"
START_CHILD = (
    "import subprocess, sys, time; time.sleep(0.5); "
    "subprocess.Popen([sys.executable, '-c', sys.argv[3], sys.argv[2]]); "
    f"{WAIT}"
)


async def main(folder: Path) -> None:
    runner, python = ProcessRunner(), Path(sys.executable)
    owned = ["-c", START_CHILD, str(folder / "owned"), str(folder / "child"), WAIT]
    await runner.launch_owned(python, owned, tool="python", env={})
    await runner.launch(python, ["-c", WAIT, str(folder / "window")], tool="python", env={})


asyncio.run(main(Path(sys.argv[1])))
time.sleep(SECONDS)
