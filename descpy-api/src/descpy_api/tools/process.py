import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError

NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def run_tool(path: Path, args: Sequence[str], *, tool: str, command: str, timeout: float) -> str:
    """Run a short command and return its stdout. `tool` and `command` name it in errors.

    This blocks, so async code must call it in a worker thread (see ADR-0002).
    """
    try:
        result = subprocess.run(
            [str(path.resolve()), *args],
            check=False,
            stdin=subprocess.DEVNULL,
            # Keeps stderr apart from stdout, because adb prints server notices to it.
            capture_output=True,
            creationflags=NO_WINDOW_FLAGS,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        # subprocess.run kills and waits for the child before raising.
        raise ToolExecutionError(f"{tool} {command} command timed out") from exc
    except OSError as exc:
        raise ToolUnavailableError(f"{tool} unavailable: binary could not be started") from exc
    if result.returncode != 0:
        raise ToolExecutionError(
            f"{tool} {command} command failed with exit status {result.returncode}"
        )
    return result.stdout.decode("utf-8", errors="replace")
