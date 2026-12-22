from descpy_api.domain.camera.entities import CameraSettings
from descpy_api.domain.camera.ports import CameraSettingsStore


class GetCameraSettings:
    """Return the last-used Camera settings, or defaults on first use."""

    def __init__(self, store: CameraSettingsStore) -> None:
        self._store = store

    async def execute(self) -> CameraSettings:
        return await self._store.load() or CameraSettings()
