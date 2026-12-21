"""Exhaustive domain tests for MirrorSettings and DexSettings."""

from itertools import product

import pytest

from descpy_api.domain.dex.entities import DexOnClose, DexResolution, DexSettings
from descpy_api.domain.mirror.entities import (
    _QUALITY_PRESETS,
    MAIN_DISPLAY_ID,
    MAX_DISPLAY_ID,
    MirrorQuality,
    MirrorSettings,
    PhoneScreen,
)
from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.profiler import (
    AudioConfig,
    DeviceConfig,
    DisplayConfig,
    Profiler,
    VideoConfig,
    VirtualDisplayConfig,
    WindowConfig,
)
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

SERIAL = "emulator-5554"


def _flags(options) -> list[str]:
    return [arg for arg in build_scrcpy_args(options) if not arg.startswith("--serial=")]


# Mirror


def test_every_mirror_combination_produces_valid_scrcpy_options():
    combos = product(
        (0, 2),
        MirrorQuality,
        (True, False),
        PhoneScreen,
        WindowMode,
    )
    for display_id, quality, audio, phone_screen, window_mode in combos:
        settings = MirrorSettings(
            display_id=display_id,
            quality=quality,
            audio=audio,
            phone_screen=phone_screen,
            window_mode=window_mode,
        )
        options = settings.to_profiler().to_scrcpy_options(SERIAL)
        args = build_scrcpy_args(options)

        assert f"--serial={SERIAL}" in args
        assert f"--display-id={display_id}" in args
        assert "--stay-awake" in args
        assert "--no-control" not in args
        assert all(not arg.startswith("--start-app") for arg in args)
        assert "--no-vd-system-decorations" not in args


def test_mirror_to_profiler_returns_structured_profile():
    profiler = MirrorSettings(
        display_id=2,
        quality=MirrorQuality.LOW,
        audio=False,
        phone_screen=PhoneScreen.OFF,
        window_mode=WindowMode.FULLSCREEN,
    ).to_profiler()

    assert profiler == Profiler(
        display=DisplayConfig(id=2),
        video=VideoConfig(enabled=True, max_size=1024, bit_rate="2M", max_fps=30),
        audio=AudioConfig(enabled=False),
        device=DeviceConfig(stay_awake=True, turn_screen_off=True),
        window=WindowConfig(mode=WindowMode.FULLSCREEN),
    )


def test_mirror_defaults():
    options = MirrorSettings().to_profiler().to_scrcpy_options(SERIAL)
    assert _flags(options) == [
        "--display-id=0",
        "--max-fps=60.0",
        "--max-size=1600",
        "--stay-awake",
        "--video-bit-rate=8M",
    ]


@pytest.mark.parametrize(
    ("quality", "expected"),
    [
        (MirrorQuality.BEST, ["--video-bit-rate=16M"]),
        (MirrorQuality.BALANCED, ["--max-fps=60.0", "--max-size=1600", "--video-bit-rate=8M"]),
        (MirrorQuality.LOW, ["--max-fps=30.0", "--max-size=1024", "--video-bit-rate=2M"]),
    ],
)
def test_mirror_quality_flags(quality, expected):
    flags = _flags(MirrorSettings(quality=quality).to_profiler().to_scrcpy_options(SERIAL))
    for flag in expected:
        assert flag in flags
    if quality is MirrorQuality.BEST:
        assert all(not f.startswith("--max-size") and not f.startswith("--max-fps") for f in flags)


@pytest.mark.parametrize("before", MirrorQuality)
@pytest.mark.parametrize("after", MirrorQuality)
def test_quality_preset_replaces_an_earlier_one(before, after):
    changed = (
        MirrorSettings(quality=before)
        .to_profiler()
        .to_builder()
        .video(lambda v: v.codec("h265"))
        .video(_QUALITY_PRESETS[after])
        .build()
    )

    expected = MirrorSettings(quality=after).to_profiler().video
    assert changed.video == expected.model_copy(update={"codec": "h265"})


def test_mirror_audio_off_sets_no_audio():
    assert "--no-audio" not in _flags(
        MirrorSettings(audio=True).to_profiler().to_scrcpy_options(SERIAL)
    )
    assert "--no-audio" in _flags(
        MirrorSettings(audio=False).to_profiler().to_scrcpy_options(SERIAL)
    )


def test_mirror_phone_screen_flags():
    on_flags = _flags(
        MirrorSettings(phone_screen=PhoneScreen.ON).to_profiler().to_scrcpy_options(SERIAL)
    )
    assert "--stay-awake" in on_flags
    assert "--turn-screen-off" not in on_flags

    off_flags = _flags(
        MirrorSettings(phone_screen=PhoneScreen.OFF).to_profiler().to_scrcpy_options(SERIAL)
    )
    assert "--stay-awake" in off_flags
    assert "--turn-screen-off" in off_flags


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (WindowMode.NORMAL, None),
        (WindowMode.ALWAYS_ON_TOP, "--always-on-top"),
        (WindowMode.FULLSCREEN, "--fullscreen"),
    ],
)
def test_mirror_window_mode_flags(mode, expected):
    flags = _flags(MirrorSettings(window_mode=mode).to_profiler().to_scrcpy_options(SERIAL))
    assert ("--always-on-top" in flags) is (expected == "--always-on-top")
    assert ("--fullscreen" in flags) is (expected == "--fullscreen")


@pytest.mark.parametrize("bad_id", [-1, MAX_DISPLAY_ID + 1, True, False])
def test_mirror_rejects_out_of_range_display_id(bad_id):
    with pytest.raises(ValueError, match="display_id"):
        MirrorSettings(display_id=bad_id)


def test_mirror_from_stored_falls_back_per_field():
    restored = MirrorSettings.from_stored(
        display_id=-5,
        quality="ultra-old",
        audio=False,
        phone_screen="gone",
        window_mode="fullscreen",
    )
    assert restored == MirrorSettings(
        display_id=MAIN_DISPLAY_ID,
        quality=MirrorQuality.BALANCED,
        audio=False,
        phone_screen=PhoneScreen.ON,
        window_mode=WindowMode.FULLSCREEN,
    )


# Dex


def test_every_dex_combination_produces_valid_scrcpy_options():
    combos = product(DexResolution, DexOnClose, (True, False), WindowMode)
    for resolution, on_close, audio, window_mode in combos:
        settings = DexSettings(
            resolution=resolution,
            on_close=on_close,
            audio=audio,
            window_mode=window_mode,
        )
        options = settings.to_profiler().to_scrcpy_options(SERIAL)
        args = build_scrcpy_args(options)

        assert f"--serial={SERIAL}" in args
        assert "--display-ime-policy=fallback" in args
        assert "--no-control" not in args
        assert all(not arg.startswith("--start-app") for arg in args)
        assert "--no-vd-system-decorations" not in args


def test_dex_to_profiler_returns_structured_profile():
    profiler = DexSettings(
        resolution=DexResolution.QHD,
        on_close=DexOnClose.MOVE,
        audio=False,
        window_mode=WindowMode.ALWAYS_ON_TOP,
    ).to_profiler()

    assert profiler == Profiler(
        virtual_display=VirtualDisplayConfig(
            width=2560,
            height=1440,
            dpi=213,
            destroy_content_on_close=False,
            system_decorations=True,
            ime_policy="fallback",
        ),
        audio=AudioConfig(enabled=False),
        window=WindowConfig(mode=WindowMode.ALWAYS_ON_TOP),
    )


def test_dex_defaults():
    options = DexSettings().to_profiler().to_scrcpy_options(SERIAL)
    assert _flags(options) == [
        "--display-ime-policy=fallback",
        "--new-display=1920x1080/160",
        "--no-vd-destroy-content",
    ]


@pytest.mark.parametrize(
    ("resolution", "expected"),
    [
        (DexResolution.HD, "--new-display=1280x720/160"),
        (DexResolution.FHD, "--new-display=1920x1080/160"),
        (DexResolution.QHD, "--new-display=2560x1440/213"),
    ],
)
def test_dex_resolution_flags(resolution, expected):
    assert expected in _flags(
        DexSettings(resolution=resolution).to_profiler().to_scrcpy_options(SERIAL)
    )


def test_dex_on_close_flags():
    assert "--no-vd-destroy-content" in _flags(
        DexSettings(on_close=DexOnClose.MOVE).to_profiler().to_scrcpy_options(SERIAL)
    )
    assert "--no-vd-destroy-content" not in _flags(
        DexSettings(on_close=DexOnClose.CLOSE).to_profiler().to_scrcpy_options(SERIAL)
    )


def test_dex_audio_and_window_flags():
    flags = _flags(
        DexSettings(audio=False, window_mode=WindowMode.ALWAYS_ON_TOP)
        .to_profiler()
        .to_scrcpy_options(SERIAL)
    )
    assert "--no-audio" in flags
    assert "--always-on-top" in flags
    assert "--fullscreen" not in flags


def test_dex_from_stored_falls_back_per_field():
    restored = DexSettings.from_stored(
        resolution="800x600",
        on_close="close",
        audio="not-a-bool",
        window_mode="unknown",
    )
    assert restored == DexSettings(
        resolution=DexResolution.FHD,
        on_close=DexOnClose.CLOSE,
        audio=True,
        window_mode=WindowMode.NORMAL,
    )
