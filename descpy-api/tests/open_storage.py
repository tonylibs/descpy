"""Open storage as soon as a `go` file appears, for tests with several processes.

Usage: open_storage.py <data folder> <migrations folder> <signal folder>. The process
writes a file with its id into the signal folder once it is ready to start.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

import descpy_api.infrastructure.core.migrator  # noqa: F401  (slow, so import it early)
from descpy_api.infrastructure.core.sqlite_base import SqliteBase

data_dir, versions, signals = map(Path, sys.argv[1:])
storage = SqliteBase(data_dir, versions=versions)
(signals / f"{os.getpid()}.ready").touch()
while not (signals / "go").exists():
    time.sleep(0.001)
asyncio.run(storage.check())
