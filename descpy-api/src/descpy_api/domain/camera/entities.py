"""Built-in Camera feature settings and Profiler mapping (see ADR-0009, ADR-0010)."""

from dataclasses import dataclass
from enum import IntEnum, StrEnum

from descpy_api.domain.scrcpy.profiler import Profiler
from descpy_api.domain.stored_values import enum_or_default

# Android 12. scrcpy can't open a camera on older versions.
MIN_CAMERA_API_LEVEL = 31


class CameraFacing(StrEnum):
    BACK = "back"
    FRONT = "front"


class CameraQuality(StrEnum):
    HD = "720p"
    FHD = "1080p"
    QHD = "1440p"


class CameraRotation(IntEnum):
    """Degrees clockwise."""

    NONE = 0
    CLOCKWISE = 90
    HALF_TURN = 180
    COUNTERCLOCKWISE = 270


_MAX_SIZE: dict[CameraQuality, int] = {
    CameraQuality.HD: 1280,
    CameraQuality.FHD: 1920,
    CameraQuality.QHD: 2560,
}
# Without it, scrcpy prefers the tallest picture, so 1080p would often be 1920x1440.
_ASPECT_RATIO = "16:9"


@dataclass(frozen=True)
class CameraSettings:
    """Typed settings for opening a camera of the phone."""

    facing: CameraFacing = CameraFacing.BACK
    quality: CameraQuality = CameraQuality.FHD
    rotation: CameraRotation = CameraRotation.NONE
    microphone: bool = False

    def to_profiler(self) -> Profiler:
        """Build a reusable `Profiler` for these Camera settings.

        It leaves scrcpy's control on, because zoom and flashlight need it. scrcpy itself
        blocks other input to the phone while it shows a camera.
        """
        return (
            Profiler.builder()
            .camera(lambda c: c.facing(self.facing.value).aspect_ratio(_ASPECT_RATIO))
            .video(
                lambda v: v.max_size(_MAX_SIZE[self.quality]).orientation(str(self.rotation.value))
            )
            .audio(lambda a: a.enabled(self.microphone))
            .build()
        )

    @classmethod
    def from_stored(
        cls, *, facing: object, quality: object, rotation: object, microphone: object
    ) -> "CameraSettings":
        """Build from stored values, falling back per field when a value is no longer valid."""
        defaults = cls()
        return cls(
            facing=enum_or_default(CameraFacing, facing, defaults.facing),
            quality=enum_or_default(CameraQuality, quality, defaults.quality),
            rotation=enum_or_default(CameraRotation, rotation, defaults.rotation),
            microphone=microphone if isinstance(microphone, bool) else defaults.microphone,
        )
