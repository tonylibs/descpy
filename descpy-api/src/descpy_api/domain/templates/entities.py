"""Templates for opening an app in its own window (see ADR-0017)."""

from dataclasses import dataclass, field
from enum import StrEnum

from descpy_api.domain.scrcpy.options import DisplayImePolicy
from descpy_api.domain.scrcpy.profiler import Profiler
from descpy_api.domain.stored_values import enum_or_default


class StartingSize(StrEnum):
    PHONE = "phone"
    TABLET = "tablet"
    FHD = "1080p"
    QHD = "1440p"


class OnClose(StrEnum):
    """What happens to the app when its window is closed."""

    CLOSE = "close"
    MOVE = "move"


class OnOpen(StrEnum):
    """Whether the app goes on where it was, or is stopped first."""

    RESUME = "resume"
    RESTART = "restart"


class Keyboard(StrEnum):
    """Where the on-screen keyboard shows."""

    PHONE = "phone"
    WINDOW = "window"


class TemplateQuality(StrEnum):
    BEST = "best"
    BALANCED = "balanced"
    LOW = "low"


# One pixel is one of Android's units at this density, so each size shows as much of an app
# as a device of that shape does.
_DPI = 160
_SIZES: dict[StartingSize, tuple[int, int]] = {
    StartingSize.PHONE: (412, 915),
    StartingSize.TABLET: (1280, 800),
    StartingSize.FHD: (1920, 1080),
    StartingSize.QHD: (2560, 1440),
}
_IME_POLICIES: dict[Keyboard, DisplayImePolicy] = {
    Keyboard.PHONE: "fallback",
    Keyboard.WINDOW: "local",
}
# Bit rate and frames per second. No size: it would shrink the display of the app, and so
# change its layout.
_QUALITY: dict[TemplateQuality, tuple[str, int | None]] = {
    TemplateQuality.BEST: ("16M", None),
    TemplateQuality.BALANCED: ("8M", 60),
    TemplateQuality.LOW: ("2M", 30),
}


@dataclass(frozen=True)
class TemplateSettings:
    """The choices of a template. Those that aren't given are Default's."""

    starting_size: StartingSize = StartingSize.PHONE
    on_close: OnClose = OnClose.CLOSE
    on_open: OnOpen = OnOpen.RESUME
    keyboard: Keyboard = Keyboard.PHONE
    audio: bool = True
    quality: TemplateQuality = TemplateQuality.BEST

    def to_profiler(self) -> Profiler:
        """Build the `Profiler` of these choices, which leaves out the app.

        `on_open` is therefore not in it: scrcpy takes it together with the package.
        """
        width, height = _SIZES[self.starting_size]
        bit_rate, max_fps = _QUALITY[self.quality]
        return (
            Profiler.builder()
            .virtual_display(
                lambda d: (
                    d.resolution(width, height)
                    .dpi(_DPI)
                    .flex()
                    # The phone would add its taskbar to the window of the app.
                    .system_decorations(False)
                    .destroy_content_on_close(self.on_close is OnClose.CLOSE)
                    .ime_policy(_IME_POLICIES[self.keyboard])
                )
            )
            .video(lambda v: v.bit_rate(bit_rate).max_fps(max_fps))
            .audio(lambda a: a.enabled(self.audio))
            .device(lambda d: d.keep_active())
            .build()
        )

    @classmethod
    def from_stored(
        cls,
        *,
        starting_size: object,
        on_close: object,
        on_open: object,
        keyboard: object,
        audio: object,
        quality: object,
    ) -> "TemplateSettings":
        """Build from stored values, falling back per field when a value is no longer valid."""
        defaults = cls()
        return cls(
            starting_size=enum_or_default(StartingSize, starting_size, defaults.starting_size),
            on_close=enum_or_default(OnClose, on_close, defaults.on_close),
            on_open=enum_or_default(OnOpen, on_open, defaults.on_open),
            keyboard=enum_or_default(Keyboard, keyboard, defaults.keyboard),
            audio=audio if isinstance(audio, bool) else defaults.audio,
            quality=enum_or_default(TemplateQuality, quality, defaults.quality),
        )


@dataclass(frozen=True)
class AppTemplate:
    """A named set of choices for opening any app on any device."""

    id: int
    name: str
    settings: TemplateSettings = field(default_factory=TemplateSettings)

    @property
    def is_built_in(self) -> bool:
        return self.id == DEFAULT_TEMPLATE_ID


@dataclass(frozen=True)
class TemplateList:
    """Templates, and the id of the picked one."""

    templates: tuple[AppTemplate, ...]
    selected_id: int


# Never stored. Ids of user templates start at 1.
DEFAULT_TEMPLATE_ID = 0
DEFAULT_TEMPLATE = AppTemplate(DEFAULT_TEMPLATE_ID, "Default")
