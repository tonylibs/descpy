import asyncio
import os
import re
import subprocess
import sys
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError

VERSION_TIMEOUT_SECONDS = 5.0
NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
# SDL's device detection can deadlock with scrcpy's exit on Windows, so that scrcpy never
# exits after a failed connection (see ADR-0003). Other platforms ignore the variable.
SCRCPY_ENV = {"SDL_WINDOWS_DETECT_DEVICE_HOTPLUG": "0"}


@dataclass(frozen=True)
class ScrcpyVersion:
    version: str
    path: Path


async def get_scrcpy_version(path: Path, timeout: float = VERSION_TIMEOUT_SECONDS) -> ScrcpyVersion:
    # Windows uvicorn reload uses a loop without asyncio subprocess support (see ADR-0002).
    return await asyncio.to_thread(_get_scrcpy_version, path, timeout)


def _get_scrcpy_version(path: Path, timeout: float) -> ScrcpyVersion:
    binary = path.resolve()
    try:
        result = subprocess.run(
            [str(binary), "--version"],
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=NO_WINDOW_FLAGS,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        # subprocess.run kills and waits for the child before raising.
        raise ToolExecutionError("scrcpy version command timed out") from exc
    except OSError as exc:
        raise ToolUnavailableError("scrcpy unavailable: binary could not be started") from exc
    if result.returncode != 0:
        raise ToolExecutionError(
            f"scrcpy version command failed with exit status {result.returncode}"
        )
    output = result.stdout.decode("utf-8", errors="replace")
    return ScrcpyVersion(version=parse_version(output), path=binary)


async def launch_scrcpy(path: Path, args: Sequence[str]) -> None:
    """Start scrcpy and return without waiting for it to exit."""
    # Process creation blocks, so it runs in a worker thread like the version check.
    await asyncio.to_thread(_launch_scrcpy, path, args)


def _launch_scrcpy(path: Path, args: Sequence[str]) -> None:
    try:
        process = subprocess.Popen(
            [str(path.resolve()), *args],
            stdin=subprocess.DEVNULL,
            # Nobody reads the output, and a full pipe would block scrcpy.
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW_FLAGS,
            env={**os.environ, **SCRCPY_ENV},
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
