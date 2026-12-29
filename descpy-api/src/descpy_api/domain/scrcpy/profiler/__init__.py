"""Grouped, device-independent scrcpy Profiler domain layer (see ADR-0010)."""

from descpy_api.domain.scrcpy.profiler._base import (
    BaseOptionsCompiler,
    GroupName,
    GroupOptionsDecorator,
    OptionsCompiler,
    OptionsDecorator,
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
from descpy_api.domain.scrcpy.profiler.pipeline import OptionsPipeline
from descpy_api.domain.scrcpy.profiler.profiler import (
    DEFAULT_OPTIONS_COMPILER,
    Preset,
    Profiler,
    ProfilerBuilder,
    build_options_compiler,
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

__all__ = [
    "AudioBuilder",
    "AudioConfig",
    "AudioOptionsDecorator",
    "BaseOptionsCompiler",
    "CameraBuilder",
    "CameraConfig",
    "CameraOptionsDecorator",
    "DEFAULT_OPTIONS_COMPILER",
    "DeviceBuilder",
    "DeviceConfig",
    "DeviceOptionsDecorator",
    "DisplayBuilder",
    "DisplayConfig",
    "DisplayOptionsDecorator",
    "GroupName",
    "GroupOptionsDecorator",
    "OptionsCompiler",
    "OptionsDecorator",
    "OptionsPipeline",
    "Preset",
    "Profiler",
    "ProfilerBuilder",
    "VideoBuilder",
    "VideoConfig",
    "VideoOptionsDecorator",
    "VirtualDisplayBuilder",
    "VirtualDisplayConfig",
    "VirtualDisplayOptionsDecorator",
    "WindowBuilder",
    "WindowConfig",
    "WindowOptionsDecorator",
    "build_options_compiler",
]
