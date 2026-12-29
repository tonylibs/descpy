"""One import path for Python callers: the Profiler, scrcpy's options, and command helpers.

It starts nothing and touches no storage. The sidecar itself imports the modules that define
these names, never this one.
"""

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler import (
    DEFAULT_OPTIONS_COMPILER,
    AudioBuilder,
    AudioConfig,
    BaseOptionsCompiler,
    CameraBuilder,
    CameraConfig,
    DeviceBuilder,
    DeviceConfig,
    DisplayBuilder,
    DisplayConfig,
    GroupName,
    GroupOptionsDecorator,
    OptionsCompiler,
    OptionsDecorator,
    OptionsPipeline,
    Preset,
    Profiler,
    ProfilerBuilder,
    VideoBuilder,
    VideoConfig,
    VirtualDisplayBuilder,
    VirtualDisplayConfig,
    WindowBuilder,
    WindowConfig,
    build_options_compiler,
)
from descpy_api.infrastructure.scrcpy.command import (
    build_scrcpy_args,
    build_scrcpy_command,
    format_scrcpy_command,
)

__all__ = [
    "AudioBuilder",
    "AudioConfig",
    "BaseOptionsCompiler",
    "CameraBuilder",
    "CameraConfig",
    "DEFAULT_OPTIONS_COMPILER",
    "DeviceBuilder",
    "DeviceConfig",
    "DisplayBuilder",
    "DisplayConfig",
    "GroupName",
    "GroupOptionsDecorator",
    "OptionsCompiler",
    "OptionsDecorator",
    "OptionsPipeline",
    "Preset",
    "Profiler",
    "ProfilerBuilder",
    "ScrcpyOptions",
    "VideoBuilder",
    "VideoConfig",
    "VirtualDisplayBuilder",
    "VirtualDisplayConfig",
    "WindowBuilder",
    "WindowConfig",
    "WindowMode",
    "build_options_compiler",
    "build_scrcpy_args",
    "build_scrcpy_command",
    "format_scrcpy_command",
]
