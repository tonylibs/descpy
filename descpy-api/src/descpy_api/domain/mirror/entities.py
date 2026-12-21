"""Built-in Mirror feature settings and Profiler mapping (see ADR-0009, ADR-0010)."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.profiler import Profiler, VideoBuilder
from descpy_api.domain.stored_values import enum_or_default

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


def _quality(
    *, bit_rate: str, max_size: int | None = None, max_fps: float | None = None
) -> Callable[[VideoBuilder], VideoBuilder]:
    """Set every quality option, so that one preset fully replaces another."""
    return lambda v: v.max_size(max_size).bit_rate(bit_rate).max_fps(max_fps)


_QUALITY_PRESETS: dict[MirrorQuality, Callable[[VideoBuilder], VideoBuilder]] = {
    MirrorQuality.BEST: _quality(bit_rate="16M"),
    MirrorQuality.BALANCED: _quality(bit_rate="8M", max_size=1600, max_fps=60),
    MirrorQuality.LOW: _quality(bit_rate="2M", max_size=1024, max_fps=30),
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

    def to_profiler(self) -> Profiler:
        """Build a reusable `Profiler` for these Mirror settings."""
        return (
            Profiler.builder()
            .display(lambda d: d.id(self.display_id))
            .video(_QUALITY_PRESETS[self.quality])
            .audio(lambda a: a.enabled(self.audio))
            .device(
                # Without `stay_awake` the phone would soon go to sleep.
                lambda d: d.stay_awake().turn_screen_off(self.phone_screen is PhoneScreen.OFF)
            )
            .window(lambda w: w.mode(self.window_mode))
            .build()
        )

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
            quality=enum_or_default(MirrorQuality, quality, defaults.quality),
            audio=audio if isinstance(audio, bool) else defaults.audio,
            phone_screen=enum_or_default(PhoneScreen, phone_screen, defaults.phone_screen),
            window_mode=enum_or_default(WindowMode, window_mode, defaults.window_mode),
        )
