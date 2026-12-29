"""Root Profiler model, parent builder, and default decorator chain assembly."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from descpy_api.domain.scrcpy.options import CameraAR, CameraFacing, ScrcpyOptions
from descpy_api.domain.scrcpy.profiler._base import (
    BaseOptionsCompiler,
    GroupName,
    OptionsCompiler,
    _GroupBuilder,
    explicit_values,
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

    @classmethod
    def for_display(cls, id: int = 0) -> ProfilerBuilder:
        """Start a builder that shows a display of the device. The main one counts as given too."""
        return cls.builder().display(DisplayConfig(id=id))

    @classmethod
    def for_virtual_display(
        cls, width: int | None = None, height: int | None = None, dpi: int | None = None
    ) -> ProfilerBuilder:
        """Start a builder that shows a new display. scrcpy picks what isn't given."""
        given = _without_none(width=width, height=height, dpi=dpi)
        return cls.builder().virtual_display(VirtualDisplayConfig(**given))

    @classmethod
    def for_camera(
        cls, facing: CameraFacing | None = None, aspect_ratio: CameraAR | None = None
    ) -> ProfilerBuilder:
        """Start a builder that shows a camera. scrcpy picks what isn't given."""
        given = _without_none(facing=facing, aspect_ratio=aspect_ratio)
        return cls.builder().camera(CameraConfig(**given))

    def to_builder(self) -> ProfilerBuilder:
        return ProfilerBuilder(self)

    def merge(self, override: Profiler) -> Self:
        """Return a new profiler with the fields that `override` sets, also those set to None.

        A field left at its default isn't set, so it keeps the value of this profiler. A
        different capture source replaces the one of this profiler. `to_json` writes defaults
        out, so an override that was loaded from its output sets them all.
        """
        if not isinstance(override, Profiler):
            raise TypeError(f"merge takes a Profiler, not {type(override).__name__}")
        replaced: set[GroupName] = set()
        if any(getattr(override, name) is not None for name in _CAPTURE_SOURCES):
            replaced = {name for name in _CAPTURE_SOURCES if getattr(override, name) is None}
        return type(self)(
            **{
                name: _merge_config(
                    None if name in replaced else getattr(self, name), getattr(override, name)
                )
                for name in type(self).model_fields
            }
        )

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


def _merge_config[C: BaseModel](base: C | None, override: C | None) -> C | None:
    if base is None or override is None:
        return base if override is None else override
    return type(base)(**{**explicit_values(base), **explicit_values(override)})


def _without_none(**values: object) -> dict[str, Any]:
    return {name: value for name, value in values.items() if value is not None}


class ProfilerBuilder:
    """Parent builder owning one standalone sub-builder per scrcpy option group.

    Each group method takes either the group's config, which replaces what the group had, or
    a function that changes the group's builder and returns it. Calls with functions add up:
    settings that a later function does not mention keep their values.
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

    def display(
        self, configure: DisplayConfig | Callable[[DisplayBuilder], DisplayBuilder]
    ) -> Self:
        return self._configure("display", configure)

    def virtual_display(
        self,
        configure: VirtualDisplayConfig | Callable[[VirtualDisplayBuilder], VirtualDisplayBuilder],
    ) -> Self:
        return self._configure("virtual_display", configure)

    def camera(self, configure: CameraConfig | Callable[[CameraBuilder], CameraBuilder]) -> Self:
        return self._configure("camera", configure)

    def video(self, configure: VideoConfig | Callable[[VideoBuilder], VideoBuilder]) -> Self:
        return self._configure("video", configure)

    def audio(self, configure: AudioConfig | Callable[[AudioBuilder], AudioBuilder]) -> Self:
        return self._configure("audio", configure)

    def window(self, configure: WindowConfig | Callable[[WindowBuilder], WindowBuilder]) -> Self:
        return self._configure("window", configure)

    def device(self, configure: DeviceConfig | Callable[[DeviceBuilder], DeviceBuilder]) -> Self:
        return self._configure("device", configure)

    def clear(self, group: GroupName) -> Self:
        if group not in self._groups:
            raise ValueError(f"unknown profiler group: {group!r}")
        self._groups[group].reset()
        return self

    def clear_source(self) -> Self:
        """Clear the display, virtual display or camera, to set another one."""
        for group in _CAPTURE_SOURCES:
            self.clear(group)
        return self

    def apply(self, *presets: Preset) -> Self:
        """Run presets in order. Each can change several groups, and returns this builder."""
        for preset in presets:
            if preset(self) is not self:
                raise TypeError(f"the preset {preset!r} must return the builder it was given")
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

    def _configure(self, group: GroupName, configure: BaseModel | Callable[[Any], Any]) -> Self:
        builder = self._groups[group]
        if isinstance(configure, builder.model_cls):
            builder._set(configure)
            return self
        # A class is callable too, but passing one is a mistake.
        if not callable(configure) or isinstance(configure, type):
            raise TypeError(
                f"{group} takes a {builder.model_cls.__name__} or a function, not {configure!r}"
            )
        # Anything else that it returns, such as a new config, would be lost without notice.
        if configure(builder) is not builder:
            raise TypeError(f"the {group} function must return the builder it was given")
        return self


# Changes any number of groups. See `ProfilerBuilder.apply`.
Preset = Callable[[ProfilerBuilder], ProfilerBuilder]
