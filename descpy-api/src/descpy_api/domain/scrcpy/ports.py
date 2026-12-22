from typing import Protocol

from descpy_api.domain.scrcpy.entities import Display, ScrcpyVersion
from descpy_api.domain.scrcpy.options import ScrcpyOptions


class ScrcpyVersionProvider(Protocol):
    async def get_version(self) -> ScrcpyVersion:
        """Return the version and location of scrcpy; raises `ToolError` when it can't."""
        ...


class DisplayLister(Protocol):
    async def list_displays(self, serial: str) -> list[Display]:
        """Return the active displays of a device; raises `ToolError` when it can't."""
        ...


class ScrcpyLauncher(Protocol):
    async def launch(self, options: ScrcpyOptions) -> None:
        """Start scrcpy without waiting for it; raises `ToolError` when it can't start."""
        ...

    async def launch_watched(self, options: ScrcpyOptions) -> None:
        """Start scrcpy and return once it ran for a while or ended normally.

        Raises `ToolUnavailableError` when it can't start, and `ToolExecutionError` when it
        fails soon after. A return is no proof of a visible picture.
        """
        ...
