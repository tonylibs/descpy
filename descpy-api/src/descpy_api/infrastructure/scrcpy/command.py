"""Pure scrcpy argument construction and command display formatting."""

import shlex
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from descpy_api.domain.scrcpy.options import CLI_OPTIONS, CliOption, ScrcpyOptions, reject_nul

Platform = Literal["windows", "posix"]


def build_scrcpy_args(options: ScrcpyOptions) -> list[str]:
    """Serialize options into arguments, ordered by field name; unset options are omitted."""
    args = (_format_arg(option, getattr(options, name)) for name, option in CLI_OPTIONS.items())
    return [arg for arg in args if arg is not None]


def _format_arg(option: CliOption, value: object) -> str | None:
    match option.mode, value:
        case _, None:
            return None
        case "switch" | "optional", bool():
            return option.flag if value else None
        case "optional_bool", bool():
            return f"{option.flag}={str(value).lower()}"
        case _:
            return f"{option.flag}={value}"


def build_scrcpy_command(binary: Path, options: ScrcpyOptions) -> list[str]:
    """Prepend a supplied binary path, without resolving, discovering or starting it."""
    return [reject_nul(str(binary), "binary path"), *build_scrcpy_args(options)]


def format_scrcpy_command(command: Sequence[str], *, platform: Platform | None = None) -> str:
    """Format a preview; execute the original list directly with shell=False.

    Windows formatting follows process-argument rules, not cmd.exe or PowerShell
    escaping. The returned string is for display, not shell execution.
    """
    if isinstance(command, (str, bytes)):
        raise TypeError("command must be a sequence of argument strings")
    if platform is None:
        platform = "windows" if sys.platform == "win32" else "posix"
    if platform not in {"windows", "posix"}:
        raise ValueError("platform must be windows or posix")
    for arg in command:
        reject_nul(arg, "command arguments")
    return subprocess.list2cmdline(command) if platform == "windows" else shlex.join(command)
