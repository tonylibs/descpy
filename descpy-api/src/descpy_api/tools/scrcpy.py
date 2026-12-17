import asyncio
import os
import re
import subprocess
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.tools.process import NO_WINDOW_FLAGS, run_tool

VERSION_TIMEOUT_SECONDS = 5.0
# SDL's device detection can deadlock with scrcpy's exit on Windows, so that scrcpy never
# exits after a failed connection (see ADR-0003). Other platforms ignore the variable.
SCRCPY_ENV = {"SDL_WINDOWS_DETECT_DEVICE_HOTPLUG": "0"}


@dataclass(frozen=True)
class ScrcpyVersion:
    version: str
    path: Path


async def get_scrcpy_version(path: Path, timeout: float = VERSION_TIMEOUT_SECONDS) -> ScrcpyVersion:
    binary = path.resolve()
    # Windows uvicorn reload uses a loop without asyncio subprocess support (see ADR-0002).
    output = await asyncio.to_thread(
        run_tool, binary, ["--version"], tool="scrcpy", command="version", timeout=timeout
    )
    return ScrcpyVersion(version=parse_version(output), path=binary)


async def launch_scrcpy(path: Path, args: Sequence[str], *, adb: Path) -> None:
    """Start scrcpy and return without waiting for it to exit.

    scrcpy uses the given adb. Two adb versions would keep stopping each other's server,
    so listing devices with another one could end a running mirror.
    """
    # Process creation blocks, so it runs in a worker thread like the version check.
    await asyncio.to_thread(_launch_scrcpy, path, args, adb)


def _launch_scrcpy(path: Path, args: Sequence[str], adb: Path) -> None:
    try:
        process = subprocess.Popen(
            [str(path.resolve()), *args],
            stdin=subprocess.DEVNULL,
            # Nobody reads the output, and a full pipe would block scrcpy.
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW_FLAGS,
            env={**os.environ, **SCRCPY_ENV, "ADB": str(adb.resolve())},
        )
    except OSError as exc:
        raise ToolUnavailableError("scrcpy unavailable: binary could not be started") from exc
    # On POSIX an exited child stays a zombie until it is waited for. A daemon thread
    # does not keep the sidecar alive while a mirror window is open.
    threading.Thread(target=process.wait, name="scrcpy-reaper", daemon=True).start()


def parse_version(output: str) -> str:
    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    match = re.match(r"^scrcpy\s+(\S+)", first_line)
    if match is None:
        raise ToolExecutionError("scrcpy version output could not be parsed")
    return match.group(1)
