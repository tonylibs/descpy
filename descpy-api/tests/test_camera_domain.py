"""Domain tests for CameraSettings."""

from itertools import product

import pytest

from descpy_api.domain.camera.entities import (
    CameraFacing,
    CameraQuality,
    CameraRotation,
    CameraSettings,
)
from descpy_api.domain.dex.entities import DexResolution
from descpy_api.domain.scrcpy.profiler import AudioConfig, CameraConfig, Profiler, VideoConfig
from descpy_api.domain.stored_values import enum_or_default
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

SERIAL = "emulator-5554"
MAX_SIZES = {CameraQuality.HD: 1280, CameraQuality.FHD: 1920, CameraQuality.QHD: 2560}


@pytest.mark.parametrize(
    ("facing", "quality", "rotation", "microphone"),
    list(product(CameraFacing, CameraQuality, CameraRotation, (True, False))),
)
def test_every_combination_sets_exactly_its_flags(facing, quality, rotation, microphone):
    settings = CameraSettings(facing, quality, rotation, microphone)

    # Comparing all arguments also proves that no other flag, such as --no-control, is set.
    assert build_scrcpy_args(settings.to_profiler().to_scrcpy_options(SERIAL)) == [
        "--camera-ar=16:9",
        f"--camera-facing={facing}",
        f"--max-size={MAX_SIZES[quality]}",
        *([] if microphone else ["--no-audio"]),
        f"--orientation={int(rotation)}",
        f"--serial={SERIAL}",
        "--video-source=camera",
    ]


def test_defaults():
    assert CameraSettings() == CameraSettings(
        facing=CameraFacing.BACK,
        quality=CameraQuality.FHD,
        rotation=CameraRotation.NONE,
        microphone=False,
    )
    assert CameraSettings().to_profiler() == Profiler(
        camera=CameraConfig(facing="back", aspect_ratio="16:9"),
        video=VideoConfig(max_size=1920, orientation="0"),
        audio=AudioConfig(enabled=False),
    )


def test_from_stored_falls_back_per_field():
    assert CameraSettings.from_stored(
        facing="front", quality="8K", rotation=45, microphone=1
    ) == CameraSettings(facing=CameraFacing.FRONT)
    assert CameraSettings.from_stored(
        facing="external", quality="720p", rotation=270, microphone=True
    ) == CameraSettings(
        quality=CameraQuality.HD, rotation=CameraRotation.COUNTERCLOCKWISE, microphone=True
    )


@pytest.mark.parametrize("value", [True, False, 45, "90", None, [], b"90"])
def test_stored_number_that_is_no_member_falls_back(value):
    default = CameraRotation.HALF_TURN
    assert enum_or_default(CameraRotation, value, default) is default


@pytest.mark.parametrize("value", [True, 1, "800x600", None, []])
def test_stored_text_that_is_no_member_falls_back(value):
    assert enum_or_default(DexResolution, value, DexResolution.HD) is DexResolution.HD


def test_stored_members_are_kept():
    assert enum_or_default(CameraRotation, 90, CameraRotation.NONE) is CameraRotation.CLOCKWISE
    assert enum_or_default(DexResolution, "2560x1440", DexResolution.HD) is DexResolution.QHD
