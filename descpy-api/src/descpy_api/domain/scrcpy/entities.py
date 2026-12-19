from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ScrcpyVersion:
    version: str
    path: Path
