from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


@dataclass(frozen=True)
class ScrcpyVersion:
    version: str
    path: Path


@dataclass(frozen=True)
class Display:
    """An active display of a device. `size` is its width and height, if known."""

    id: int
    size: str | None


class WindowMode(StrEnum):
    """How scrcpy opens its window."""

    NORMAL = "normal"
    ALWAYS_ON_TOP = "always_on_top"
    FULLSCREEN = "fullscreen"
