from dataclasses import dataclass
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
