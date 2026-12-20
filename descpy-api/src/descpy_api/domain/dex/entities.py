"""Built-in Dex feature settings and scrcpy option mapping (see ADR-0009)."""

from dataclasses import dataclass
from enum import StrEnum

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.options import ScrcpyOptions


class DexResolution(StrEnum):
    HD = "1280x720"
    FHD = "1920x1080"
    QHD = "2560x1440"


class DexOnClose(StrEnum):
    MOVE = "move"
    CLOSE = "close"


_NEW_DISPLAY: dict[DexResolution, str] = {
    DexResolution.HD: "1280x720/160",
    DexResolution.FHD: "1920x1080/160",
    # As much room as 1920x1080, but sharper.
    DexResolution.QHD: "2560x1440/213",
}


@dataclass(frozen=True)
class DexSettings:
    """Typed settings for launching Dex."""

    resolution: DexResolution = DexResolution.FHD
    on_close: DexOnClose = DexOnClose.MOVE
    audio: bool = True
    window_mode: WindowMode = WindowMode.NORMAL

    def to_scrcpy_options(self, serial: str) -> ScrcpyOptions:
        """Build validated `ScrcpyOptions` for running Dex on `serial`."""
        kwargs: dict[str, object] = {
            "serial": serial,
            "new_display": _NEW_DISPLAY[self.resolution],
            # The keyboard shows on the phone.
            "display_ime_policy": "fallback",
        }
        if self.on_close is DexOnClose.MOVE:
            kwargs["no_vd_destroy_content"] = True
        if not self.audio:
            kwargs["no_audio"] = True
        if self.window_mode is WindowMode.ALWAYS_ON_TOP:
            kwargs["always_on_top"] = True
        elif self.window_mode is WindowMode.FULLSCREEN:
            kwargs["fullscreen"] = True
        return ScrcpyOptions.model_validate(kwargs)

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
            resolution=_enum_or_default(DexResolution, resolution, defaults.resolution),
            on_close=_enum_or_default(DexOnClose, on_close, defaults.on_close),
            audio=audio if isinstance(audio, bool) else defaults.audio,
            window_mode=_enum_or_default(WindowMode, window_mode, defaults.window_mode),
        )


def _enum_or_default[E: StrEnum](enum_type: type[E], value: object, default: E) -> E:
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError:
            return default
    return default
