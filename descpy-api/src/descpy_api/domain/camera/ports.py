from typing import Protocol

from descpy_api.domain.camera.entities import CameraSettings


class CameraSettingsStore(Protocol):
    """Persists the last-used Camera settings."""

    async def load(self) -> CameraSettings | None:
        """Return the last saved Camera settings, or `None` if never saved."""
        ...

    async def save(self, settings: CameraSettings) -> None:
        """Save the last-used Camera settings, replacing any previous row."""
        ...
