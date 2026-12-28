import logging

from descpy_api.domain.devices.entities import AndroidVersion
from descpy_api.domain.devices.ports import AndroidVersionReader
from descpy_api.domain.errors import ToolExecutionError, UnsupportedDeviceError

logger = logging.getLogger(__name__)

# The app shows these texts to the user as they are.
_NO_ANSWER = "The phone didn't answer. Check that it is connected, then try again."


async def require_android(
    versions: AndroidVersionReader, serial: str, *, api_level: int, release: str, feature: str
) -> AndroidVersion:
    """Return the Android version of a phone, or refuse one that is too old or not attached."""
    try:
        android = await versions.read_android_version(serial)
    except ToolExecutionError as exc:
        logger.warning("could not read the Android version: %s", exc)
        raise ToolExecutionError(_NO_ANSWER) from exc
    if android.api_level < api_level:
        raise UnsupportedDeviceError(
            f"{feature} needs Android {release} or later. This phone has Android {android.release}."
        )
    return android
