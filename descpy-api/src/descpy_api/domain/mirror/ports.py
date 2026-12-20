from typing import Protocol

from descpy_api.domain.mirror.entities import MirrorSettings


class MirrorSettingsStore(Protocol):
    """Persists the last-used Mirror settings."""

    async def load(self) -> MirrorSettings | None:
        """Return the last saved Mirror settings, or `None` if never saved."""
        ...

    async def save(self, settings: MirrorSettings) -> None:
        """Save the last-used Mirror settings, replacing any previous row."""
        ...
