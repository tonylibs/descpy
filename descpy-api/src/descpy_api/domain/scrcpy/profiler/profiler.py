"""Root Profiler model, parent builder, and default decorator chain assembly."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler._base import (
    BaseOptionsCompiler,
    OptionsCompiler,
    _GroupBuilder,
)
from descpy_api.domain.scrcpy.profiler.audio import (
    AudioBuilder,
    AudioConfig,
    AudioOptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.device import (
    DeviceBuilder,
    DeviceConfig,
    DeviceOptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.display import (
    DisplayBuilder,
    DisplayConfig,
    DisplayOptionsDecorator,
    VirtualDisplayBuilder,
    VirtualDisplayConfig,
    VirtualDisplayOptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.video import (
    VideoBuilder,
    VideoConfig,
    VideoOptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.window import (
    WindowBuilder,
    WindowConfig,
    WindowOptionsDecorator,
)

GroupName = Literal["display", "virtual_display", "video", "audio", "window", "device"]


def build_options_compiler() -> OptionsCompiler:
    """Assemble the default Decorator chain ending in `BaseOptionsCompiler`."""
    compiler: OptionsCompiler = BaseOptionsCompiler()
    for decorator_cls in (
        DeviceOptionsDecorator,
        WindowOptionsDecorator,
        AudioOptionsDecorator,
        VideoOptionsDecorator,
        VirtualDisplayOptionsDecorator,
        DisplayOptionsDecorator,
    ):
        compiler = decorator_cls(compiler)
    return compiler


DEFAULT_OPTIONS_COMPILER: OptionsCompiler = build_options_compiler()


class Profiler(BaseModel):
    """Device-independent, grouped scrcpy launch configuration."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    display: DisplayConfig | None = None
    virtual_display: VirtualDisplayConfig | None = None
    video: VideoConfig | None = None
    audio: AudioConfig | None = None
    window: WindowConfig | None = None
    device: DeviceConfig | None = None

    @model_validator(mode="after")
    def _check_display_exclusivity(self) -> Self:
        if self.display is not None and self.virtual_display is not None:
            raise ValueError("display and virtual_display cannot both be set")
        return self

    @classmethod
    def builder(cls) -> ProfilerBuilder:
        return ProfilerBuilder()

    def to_builder(self) -> ProfilerBuilder:
        return ProfilerBuilder(self)

    def to_scrcpy_options(
        self,
        serial: str,
        *,
        compiler: OptionsCompiler = DEFAULT_OPTIONS_COMPILER,
    ) -> ScrcpyOptions:
        """Compile this profiler for `serial` into validated `ScrcpyOptions`."""
        return compiler.compile(self, {"serial": serial})

    def to_json(self) -> str:
        """Serialize to compact JSON for future template storage."""
        return self.model_dump_json(exclude_none=True)

    @classmethod
    def from_json(cls, data: str) -> Self:
        """Deserialize from stored template JSON."""
        return cls.model_validate_json(data)


class ProfilerBuilder:
    """Parent builder owning one standalone sub-builder per scrcpy option group."""

    def __init__(self, initial: Profiler | None = None) -> None:
        self._display = DisplayBuilder(initial.display if initial else None)
        self._virtual_display = VirtualDisplayBuilder(initial.virtual_display if initial else None)
        self._video = VideoBuilder(initial.video if initial else None)
        self._audio = AudioBuilder(initial.audio if initial else None)
        self._window = WindowBuilder(initial.window if initial else None)
        self._device = DeviceBuilder(initial.device if initial else None)
        self._groups: dict[GroupName, _GroupBuilder[Any]] = {
            "display": self._display,
            "virtual_display": self._virtual_display,
            "video": self._video,
            "audio": self._audio,
            "window": self._window,
            "device": self._device,
        }

    def display(self, configure: Callable[[DisplayBuilder], Any]) -> Self:
        configure(self._display)
        return self

    def virtual_display(self, configure: Callable[[VirtualDisplayBuilder], Any]) -> Self:
        configure(self._virtual_display)
        return self

    def video(self, configure: Callable[[VideoBuilder], Any]) -> Self:
        configure(self._video)
        return self

    def audio(self, configure: Callable[[AudioBuilder], Any]) -> Self:
        configure(self._audio)
        return self

    def window(self, configure: Callable[[WindowBuilder], Any]) -> Self:
        configure(self._window)
        return self

    def device(self, configure: Callable[[DeviceBuilder], Any]) -> Self:
        configure(self._device)
        return self

    def clear(self, group: GroupName) -> Self:
        if group not in self._groups:
            raise ValueError(f"unknown profiler group: {group!r}")
        self._groups[group].reset()
        return self

    def build(self) -> Profiler:
        return Profiler(
            display=self._display.build(),
            virtual_display=self._virtual_display.build(),
            video=self._video.build(),
            audio=self._audio.build(),
            window=self._window.build(),
            device=self._device.build(),
        )

    def to_scrcpy_options(
        self,
        serial: str,
        *,
        compiler: OptionsCompiler = DEFAULT_OPTIONS_COMPILER,
    ) -> ScrcpyOptions:
        return self.build().to_scrcpy_options(serial, compiler=compiler)
