from typing import Protocol

from descpy_api.domain.dex.entities import DexSettings


class DexSettingsStore(Protocol):
    """Persists the last-used Dex settings."""

    async def load(self) -> DexSettings | None:
        """Return the last saved Dex settings, or `None` if never saved."""
        ...

    async def save(self, settings: DexSettings) -> None:
        """Save the last-used Dex settings, replacing any previous row."""
        ...
