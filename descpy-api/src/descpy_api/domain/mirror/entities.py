"""Built-in Mirror feature settings and scrcpy option mapping (see ADR-0009)."""

from dataclasses import dataclass
from enum import StrEnum

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.options import ScrcpyOptions

MAIN_DISPLAY_ID = 0
# As scrcpy reads it: a non-negative signed 32-bit integer.
MAX_DISPLAY_ID = 2**31 - 1


class MirrorQuality(StrEnum):
    BEST = "best"
    BALANCED = "balanced"
    LOW = "low"


class PhoneScreen(StrEnum):
    ON = "on"
    OFF = "off"


_QUALITY_OPTIONS: dict[MirrorQuality, dict[str, object]] = {
    MirrorQuality.BEST: {"video_bit_rate": "16M"},
    MirrorQuality.BALANCED: {"max_size": 1600, "video_bit_rate": "8M", "max_fps": 60},
    MirrorQuality.LOW: {"max_size": 1024, "video_bit_rate": "2M", "max_fps": 30},
}


@dataclass(frozen=True)
class MirrorSettings:
    """Typed settings for launching Mirror."""

    display_id: int = MAIN_DISPLAY_ID
    quality: MirrorQuality = MirrorQuality.BALANCED
    audio: bool = True
    phone_screen: PhoneScreen = PhoneScreen.ON
    window_mode: WindowMode = WindowMode.NORMAL

    def __post_init__(self) -> None:
        if isinstance(self.display_id, bool) or not (0 <= self.display_id <= MAX_DISPLAY_ID):
            raise ValueError(f"display_id must be between 0 and {MAX_DISPLAY_ID}")

    def to_scrcpy_options(self, serial: str) -> ScrcpyOptions:
        """Build validated `ScrcpyOptions` for running Mirror on `serial`."""
        kwargs: dict[str, object] = {
            "serial": serial,
            "display_id": self.display_id,
            **_QUALITY_OPTIONS[self.quality],
            # Without `stay_awake` the phone would soon go to sleep.
            "stay_awake": True,
        }
        if not self.audio:
            kwargs["no_audio"] = True
        if self.phone_screen is PhoneScreen.OFF:
            kwargs["turn_screen_off"] = True
        if self.window_mode is WindowMode.ALWAYS_ON_TOP:
            kwargs["always_on_top"] = True
        elif self.window_mode is WindowMode.FULLSCREEN:
            kwargs["fullscreen"] = True
        return ScrcpyOptions.model_validate(kwargs)

    @classmethod
    def from_stored(
        cls,
        *,
        display_id: object,
        quality: object,
        audio: object,
        phone_screen: object,
        window_mode: object,
    ) -> "MirrorSettings":
        """Build from stored values, falling back per field when a value is no longer valid."""
        defaults = cls()
        return cls(
            display_id=(
                display_id
                if isinstance(display_id, int)
                and not isinstance(display_id, bool)
                and 0 <= display_id <= MAX_DISPLAY_ID
                else defaults.display_id
            ),
            quality=_enum_or_default(MirrorQuality, quality, defaults.quality),
            audio=audio if isinstance(audio, bool) else defaults.audio,
            phone_screen=_enum_or_default(PhoneScreen, phone_screen, defaults.phone_screen),
            window_mode=_enum_or_default(WindowMode, window_mode, defaults.window_mode),
        )


def _enum_or_default[E: StrEnum](enum_type: type[E], value: object, default: E) -> E:
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError:
            return default
    return default
