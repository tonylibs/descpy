"""Check the one import path that Python callers get for the Profiler and the commands."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from test_composition import side_effects

import descpy_api
from descpy_api import sdk
from descpy_api.domain.scrcpy import entities, options, profiler
from descpy_api.infrastructure.scrcpy import command
from descpy_api.tools import scrcpy_command, scrcpy_options

CANONICAL = {
    profiler: {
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
        "VideoBuilder",
        "VideoConfig",
        "VirtualDisplayBuilder",
        "VirtualDisplayConfig",
        "WindowBuilder",
        "WindowConfig",
        "build_options_compiler",
    },
    entities: {"WindowMode"},
    options: {"ScrcpyOptions"},
    command: {"build_scrcpy_args", "build_scrcpy_command", "format_scrcpy_command"},
}

EXAMPLE = """
from pathlib import Path
from descpy_api.sdk import (
    AudioConfig, Profiler, VideoConfig, build_scrcpy_args, build_scrcpy_command,
    format_scrcpy_command,
)

profile = (
    Profiler.for_display()
    .video(VideoConfig(max_size=1024))
    .audio(AudioConfig(enabled=False))
    .build()
)
options = profile.to_scrcpy_options("R5CT1234")
args = build_scrcpy_args(options)
preview = format_scrcpy_command(
    build_scrcpy_command(Path("scrcpy"), options), platform="posix"
)
"""


def test_sdk_exports_exactly_the_documented_names():
    expected = set().union(*CANONICAL.values())

    assert len(sdk.__all__) == len(expected)
    assert set(sdk.__all__) == expected


@pytest.mark.parametrize(
    ("module", "name"),
    [(module, name) for module in CANONICAL for name in sorted(CANONICAL[module])],
)
def test_sdk_names_are_those_of_the_canonical_modules(module, name):
    assert getattr(sdk, name) is getattr(module, name)


def test_a_command_can_be_built_and_previewed():
    result: dict = {}
    exec(EXAMPLE, result)

    args = ["--display-id=0", "--max-size=1024", "--no-audio", "--serial=R5CT1234"]
    assert result["args"] == args
    assert result["preview"] == f"scrcpy {' '.join(args)}"


def test_using_the_sdk_has_no_side_effects():
    assert side_effects(EXAMPLE) == []


def test_the_sdk_loads_no_app_storage_or_tools():
    code = f"{EXAMPLE}\nimport json, sys; print(json.dumps(sorted(sys.modules)))"
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=60,
    )

    loaded = json.loads(result.stdout)

    assert "descpy_api.sdk" in loaded
    unwanted = (
        "fastapi",
        "sqlalchemy",
        "sqlite3",
        "descpy_api.api",
        "descpy_api.config",
        "descpy_api.main",
        "descpy_api.infrastructure.core",
    )
    assert [m for m in loaded if m.startswith(unwanted)] == []


def test_the_package_is_marked_as_typed():
    assert (Path(descpy_api.__file__).parent / "py.typed").is_file()


def test_the_older_import_paths_give_the_same_objects():
    assert scrcpy_options.ScrcpyOptions is sdk.ScrcpyOptions
    for name in scrcpy_command.__all__:
        assert getattr(scrcpy_command, name) is getattr(sdk, name)
