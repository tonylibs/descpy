import logging

from descpy_api.application.devices.require_android import require_android
from descpy_api.domain.camera.entities import MIN_CAMERA_API_LEVEL, CameraSettings
from descpy_api.domain.camera.ports import CameraSettingsStore
from descpy_api.domain.devices.ports import AndroidVersionReader
from descpy_api.domain.errors import StorageError, ToolExecutionError
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher

logger = logging.getLogger(__name__)

# The app shows this to the user as it is.
_NOT_OPENED = (
    "The camera couldn't be opened. Close other apps that use the camera or choose a lower "
    "quality, then try again."
)


class RunCamera:
    """Open a camera of the phone with typed settings, then remember those settings."""

    def __init__(
        self,
        android_versions: AndroidVersionReader,
        launcher: ScrcpyLauncher,
        store: CameraSettingsStore,
    ) -> None:
        self._android_versions = android_versions
        self._launcher = launcher
        self._store = store

    async def execute(self, serial: str, settings: CameraSettings) -> None:
        await require_android(
            self._android_versions,
            serial,
            api_level=MIN_CAMERA_API_LEVEL,
            release="12",
            feature="Camera",
        )
        try:
            await self._launcher.launch_watched(settings.to_profiler().to_scrcpy_options(serial))
        except ToolExecutionError as exc:
            logger.warning("could not open the camera: %s", exc)
            raise ToolExecutionError(_NOT_OPENED) from exc
        try:
            await self._store.save(settings)
        except StorageError:
            # The camera is already open; failing now would make the user open it twice.
            logger.warning("could not save the settings of camera", exc_info=True)
