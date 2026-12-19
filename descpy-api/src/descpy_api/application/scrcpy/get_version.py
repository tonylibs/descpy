from descpy_api.domain.scrcpy.entities import ScrcpyVersion
from descpy_api.domain.scrcpy.ports import ScrcpyVersionProvider


class GetScrcpyVersion:
    """Report which scrcpy the sidecar uses."""

    def __init__(self, provider: ScrcpyVersionProvider) -> None:
        self._provider = provider

    async def execute(self) -> ScrcpyVersion:
        return await self._provider.get_version()
