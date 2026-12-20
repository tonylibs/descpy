from descpy_api.domain.mirror.entities import MirrorSettings
from descpy_api.domain.mirror.ports import MirrorSettingsStore


class GetMirrorSettings:
    """Return the last-used Mirror settings, or defaults on first use."""

    def __init__(self, store: MirrorSettingsStore) -> None:
        self._store = store

    async def execute(self) -> MirrorSettings:
        return await self._store.load() or MirrorSettings()
