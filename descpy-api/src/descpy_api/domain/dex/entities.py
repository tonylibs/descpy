"""Built-in Dex feature settings and Profiler mapping (see ADR-0009, ADR-0010)."""

from dataclasses import dataclass
from enum import StrEnum

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.profiler import Profiler
from descpy_api.domain.stored_values import enum_or_default


class DexResolution(StrEnum):
    HD = "1280x720"
    FHD = "1920x1080"
    QHD = "2560x1440"


class DexOnClose(StrEnum):
    MOVE = "move"
    CLOSE = "close"


_DEX_DISPLAY: dict[DexResolution, tuple[int, int, int]] = {
    DexResolution.HD: (1280, 720, 160),
    DexResolution.FHD: (1920, 1080, 160),
    # As much room as 1920x1080, but sharper.
    DexResolution.QHD: (2560, 1440, 213),
}


@dataclass(frozen=True)
class DexSettings:
    """Typed settings for launching Dex."""

    resolution: DexResolution = DexResolution.FHD
    on_close: DexOnClose = DexOnClose.MOVE
    audio: bool = True
    window_mode: WindowMode = WindowMode.NORMAL

    def to_profiler(self) -> Profiler:
        """Build a reusable `Profiler` for these Dex settings."""
        width, height, dpi = _DEX_DISPLAY[self.resolution]
        return (
            Profiler.builder()
            .virtual_display(
                lambda d: (
                    d.resolution(width, height)
                    .dpi(dpi)
                    .destroy_content_on_close(self.on_close is DexOnClose.CLOSE)
                    # The keyboard shows on the phone.
                    .ime_policy("fallback")
                )
            )
            .audio(lambda a: a.enabled(self.audio))
            .window(lambda w: w.mode(self.window_mode))
            .build()
        )

    @classmethod
    def from_stored(
        cls,
        *,
        resolution: object,
        on_close: object,
        audio: object,
        window_mode: object,
    ) -> "DexSettings":
        """Build from stored values, falling back per field when a value is no longer valid."""
        defaults = cls()
        return cls(
            resolution=enum_or_default(DexResolution, resolution, defaults.resolution),
            on_close=enum_or_default(DexOnClose, on_close, defaults.on_close),
            audio=audio if isinstance(audio, bool) else defaults.audio,
            window_mode=enum_or_default(WindowMode, window_mode, defaults.window_mode),
        )
