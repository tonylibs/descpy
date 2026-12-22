import logging

from descpy_api.domain.camera.entities import MIN_CAMERA_API_LEVEL, CameraSettings
from descpy_api.domain.camera.ports import AndroidVersionReader, CameraSettingsStore
from descpy_api.domain.errors import StorageError, ToolExecutionError, UnsupportedDeviceError
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher

logger = logging.getLogger(__name__)

# The app shows these to the user as they are.
_NO_ANSWER = "The phone didn't answer. Check that it is connected, then try again."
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
        await self._check_android_version(serial)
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

    async def _check_android_version(self, serial: str) -> None:
        """Refuse phones that are too old, and those that aren't attached."""
        try:
            android = await self._android_versions.read_android_version(serial)
        except ToolExecutionError as exc:
            logger.warning("could not read the Android version: %s", exc)
            raise ToolExecutionError(_NO_ANSWER) from exc
        if android.api_level < MIN_CAMERA_API_LEVEL:
            raise UnsupportedDeviceError(
                f"Camera needs Android 12 or later. This phone has Android {android.release}."
            )
