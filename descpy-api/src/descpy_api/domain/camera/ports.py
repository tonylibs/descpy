from typing import Protocol

from descpy_api.domain.camera.entities import CameraSettings
from descpy_api.domain.devices.entities import AndroidVersion


class CameraSettingsStore(Protocol):
    """Persists the last-used Camera settings."""

    async def load(self) -> CameraSettings | None:
        """Return the last saved Camera settings, or `None` if never saved."""
        ...

    async def save(self, settings: CameraSettings) -> None:
        """Save the last-used Camera settings, replacing any previous row."""
        ...


class AndroidVersionReader(Protocol):
    async def read_android_version(self, serial: str) -> AndroidVersion:
        """Ask a device for its Android version; raises `ToolError` when it doesn't answer."""
        ...
