import asyncio
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError

VERSION_TIMEOUT_SECONDS = 5.0
_NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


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
            creationflags=_NO_WINDOW_FLAGS,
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


def parse_version(output: str) -> str:
    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    match = re.match(r"^scrcpy\s+(\S+)", first_line)
    if match is None:
        raise ToolExecutionError("scrcpy version output could not be parsed")
    return match.group(1)
