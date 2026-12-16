"""Pure scrcpy argument construction and command display formatting."""

import shlex
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from descpy_api.tools.scrcpy_settings import CliOption, ScrcpySettings


def build_scrcpy_args(settings: ScrcpySettings) -> list[str]:
    """Serialize supported settings into arguments, ordered by field name."""
    args: list[str] = []
    for name, field in sorted(ScrcpySettings.model_fields.items()):
        option = next(item for item in field.metadata if isinstance(item, CliOption))
        value = getattr(settings, name)
        if value is None:
            continue
        if option.mode == "switch":
            if value:
                args.append(option.flag)
        elif option.mode == "optional" and isinstance(value, bool):
            if option.boolean_value:
                args.append(f"{option.flag}={str(value).lower()}")
            elif value:
                args.append(option.flag)
        else:
            args.append(f"{option.flag}={value}")
    return args


def build_scrcpy_command(binary: Path, settings: ScrcpySettings) -> list[str]:
    """Prepend a supplied binary path, without discovering or starting a binary."""
    path = str(binary)
    if "\x00" in path:
        raise ValueError("binary path must not contain NUL characters")
    return [path, *build_scrcpy_args(settings)]


def format_scrcpy_command(
    command: Sequence[str],
    *,
    platform: Literal["windows", "posix"] | None = None,
) -> str:
    """Format a preview; execute the original list directly with shell=False.

    Windows formatting follows process-argument rules, not cmd.exe or PowerShell
    escaping. The returned string is for display, not shell execution.
    """
    if platform is None:
        platform = "windows" if sys.platform == "win32" else "posix"
    if platform not in {"windows", "posix"}:
        raise ValueError("platform must be windows or posix")
    if isinstance(command, (str, bytes)):
        raise TypeError("command must be a sequence of argument strings")
    if any("\x00" in arg for arg in command):
        raise ValueError("command arguments must not contain NUL characters")
    return subprocess.list2cmdline(command) if platform == "windows" else shlex.join(command)
