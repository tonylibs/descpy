"""Root Profiler model, parent builder, and default decorator chain assembly."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler._base import (
    BaseOptionsCompiler,
    GroupName,
    OptionsCompiler,
    _GroupBuilder,
)
from descpy_api.domain.scrcpy.profiler.audio import (
    AudioBuilder,
    AudioConfig,
    AudioOptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.camera import (
    CameraBuilder,
    CameraConfig,
    CameraOptionsDecorator,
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


def build_options_compiler() -> OptionsCompiler:
    """Wrap `BaseOptionsCompiler` in one decorator per group.

    The groups set different options, so their order does not matter.
    """
    compiler: OptionsCompiler = BaseOptionsCompiler()
    for decorator_cls in (
        DeviceOptionsDecorator,
        WindowOptionsDecorator,
        AudioOptionsDecorator,
        VideoOptionsDecorator,
        CameraOptionsDecorator,
        VirtualDisplayOptionsDecorator,
        DisplayOptionsDecorator,
    ):
        compiler = decorator_cls(compiler)
    return compiler


DEFAULT_OPTIONS_COMPILER: OptionsCompiler = build_options_compiler()

# scrcpy shows one of them.
_CAPTURE_SOURCES: tuple[GroupName, ...] = ("display", "virtual_display", "camera")


class Profiler(BaseModel):
    """Device-independent, grouped scrcpy launch configuration."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    display: DisplayConfig | None = None
    virtual_display: VirtualDisplayConfig | None = None
    camera: CameraConfig | None = None
    video: VideoConfig | None = None
    audio: AudioConfig | None = None
    window: WindowConfig | None = None
    device: DeviceConfig | None = None

    @model_validator(mode="after")
    def _check_single_capture_source(self) -> Self:
        sources = [name for name in _CAPTURE_SOURCES if getattr(self, name) is not None]
        if len(sources) > 1:
            raise ValueError(f"{' and '.join(sources)} cannot be set together")
        return self

    @model_validator(mode="after")
    def _check_window_leaves_the_size_to_a_flexible_display(self) -> Self:
        # scrcpy refuses both together, but only once it runs.
        is_flexible = self.virtual_display is not None and self.virtual_display.flex
        window = self.window
        has_size = window is not None and (window.width, window.height) != (None, None)
        if is_flexible and has_size:
            raise ValueError("a flexible display cannot have a window size")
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
        return ScrcpyOptions.model_validate(compiler.compile(self, {"serial": serial}))

    def to_json(self) -> str:
        """Serialize to compact JSON for future template storage."""
        return self.model_dump_json(exclude_none=True)

    @classmethod
    def from_json(cls, data: str) -> Self:
        """Deserialize from stored template JSON."""
        return cls.model_validate_json(data)


class ProfilerBuilder:
    """Parent builder owning one standalone sub-builder per scrcpy option group.

    Each group method takes a function that changes the group's builder and returns it.
    Calls add up: settings that a later function does not mention keep their values.
    """

    def __init__(self, initial: Profiler | None = None) -> None:
        start = initial or Profiler()
        self._groups: dict[GroupName, _GroupBuilder[Any]] = {
            "display": DisplayBuilder(start.display),
            "virtual_display": VirtualDisplayBuilder(start.virtual_display),
            "camera": CameraBuilder(start.camera),
            "video": VideoBuilder(start.video),
            "audio": AudioBuilder(start.audio),
            "window": WindowBuilder(start.window),
            "device": DeviceBuilder(start.device),
        }

    def display(self, configure: Callable[[DisplayBuilder], DisplayBuilder]) -> Self:
        return self._configure("display", configure)

    def virtual_display(
        self, configure: Callable[[VirtualDisplayBuilder], VirtualDisplayBuilder]
    ) -> Self:
        return self._configure("virtual_display", configure)

    def camera(self, configure: Callable[[CameraBuilder], CameraBuilder]) -> Self:
        return self._configure("camera", configure)

    def video(self, configure: Callable[[VideoBuilder], VideoBuilder]) -> Self:
        return self._configure("video", configure)

    def audio(self, configure: Callable[[AudioBuilder], AudioBuilder]) -> Self:
        return self._configure("audio", configure)

    def window(self, configure: Callable[[WindowBuilder], WindowBuilder]) -> Self:
        return self._configure("window", configure)

    def device(self, configure: Callable[[DeviceBuilder], DeviceBuilder]) -> Self:
        return self._configure("device", configure)

    def clear(self, group: GroupName) -> Self:
        if group not in self._groups:
            raise ValueError(f"unknown profiler group: {group!r}")
        self._groups[group].reset()
        return self

    def build(self) -> Profiler:
        return Profiler(**{name: builder.build() for name, builder in self._groups.items()})

    def to_scrcpy_options(
        self,
        serial: str,
        *,
        compiler: OptionsCompiler = DEFAULT_OPTIONS_COMPILER,
    ) -> ScrcpyOptions:
        return self.build().to_scrcpy_options(serial, compiler=compiler)

    def _configure(self, group: GroupName, configure: Callable[[Any], Any]) -> Self:
        builder = self._groups[group]
        # Anything else that it returns, such as a new config, would be lost without notice.
        if configure(builder) is not builder:
            raise TypeError(f"the {group} function must return the builder it was given")
        return self
