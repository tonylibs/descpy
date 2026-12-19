from typing import Protocol

from descpy_api.domain.scrcpy.entities import ScrcpyVersion


class ScrcpyVersionProvider(Protocol):
    async def get_version(self) -> ScrcpyVersion:
        """Return the version and location of scrcpy; raises `ToolError` when it can't."""
        ...
