from descpy_api.domain.dex.entities import DexSettings
from descpy_api.domain.dex.ports import DexSettingsStore


class GetDexSettings:
    """Return the last-used Dex settings, or defaults on first use."""

    def __init__(self, store: DexSettingsStore) -> None:
        self._store = store

    async def execute(self) -> DexSettings:
        return await self._store.load() or DexSettings()
