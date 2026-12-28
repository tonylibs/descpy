"""Unit tests for the grouped scrcpy Profiler domain layer (ADR-0010)."""

import json
import shutil
import subprocess
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler import (
    DEFAULT_OPTIONS_COMPILER,
    AudioBuilder,
    AudioConfig,
    AudioOptionsDecorator,
    BaseOptionsCompiler,
    CameraBuilder,
    CameraConfig,
    CameraOptionsDecorator,
    DeviceBuilder,
    DeviceConfig,
    DeviceOptionsDecorator,
    DisplayBuilder,
    DisplayConfig,
    DisplayOptionsDecorator,
    OptionsCompiler,
    OptionsDecorator,
    Profiler,
    ProfilerBuilder,
    VideoBuilder,
    VideoConfig,
    VideoOptionsDecorator,
    VirtualDisplayBuilder,
    VirtualDisplayConfig,
    VirtualDisplayOptionsDecorator,
    WindowBuilder,
    WindowConfig,
    WindowOptionsDecorator,
    build_options_compiler,
)
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

SERIAL = "1A2B3C4D"
I32_MAX = 2**31 - 1
SCREEN_OFF_MAX = I32_MAX // 1000


# ---------------------------------------------------------------------------
# Data model, schema shape, immutability, strictness, and invariants
# ---------------------------------------------------------------------------


def test_supported_profiler_and_group_fields_are_explicit():
    assert set(Profiler.model_fields) == {
        "display",
        "virtual_display",
        "camera",
        "video",
        "audio",
        "window",
        "device",
    }
    assert set(CameraConfig.model_fields) == {"facing", "aspect_ratio"}
    assert set(DisplayConfig.model_fields) == {"id"}
    assert set(VirtualDisplayConfig.model_fields) == {
        "width",
        "height",
        "dpi",
        "flex",
        "destroy_content_on_close",
        "system_decorations",
        "ime_policy",
    }
    assert set(VideoConfig.model_fields) == {
        "enabled",
        "max_size",
        "bit_rate",
        "max_fps",
        "codec",
        "buffer_ms",
        "orientation",
    }
    assert set(AudioConfig.model_fields) == {
        "enabled",
        "source",
        "codec",
        "bit_rate",
        "buffer_ms",
        "output_buffer_ms",
        "duplicate",
        "required",
    }
    assert set(WindowConfig.model_fields) == {
        "mode",
        "title",
        "width",
        "height",
        "x",
        "y",
        "borderless",
        "disable_screensaver",
    }
    assert set(DeviceConfig.model_fields) == {
        "stay_awake",
        "keep_active",
        "turn_screen_off",
        "power_off_on_close",
        "show_touches",
        "screen_off_timeout_s",
    }


def test_profiler_and_group_configs_are_immutable():
    profiler = Profiler(
        display=DisplayConfig(id=0),
        video=VideoConfig(max_size=1600),
        audio=AudioConfig(enabled=True),
        window=WindowConfig(title="Phone"),
        device=DeviceConfig(stay_awake=True),
    )
    vd = VirtualDisplayConfig(width=1920, height=1080, dpi=160)

    with pytest.raises(ValidationError):
        profiler.video = None  # type: ignore[misc]
    with pytest.raises(ValidationError):
        profiler.display.id = 2  # type: ignore[misc]
    with pytest.raises(ValidationError):
        vd.dpi = 240  # type: ignore[misc]
    with pytest.raises(ValidationError):
        profiler.video.enabled = False  # type: ignore[misc]
    with pytest.raises(ValidationError):
        profiler.audio.enabled = False  # type: ignore[misc]
    with pytest.raises(ValidationError):
        profiler.window.title = "Other"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        profiler.device.stay_awake = False  # type: ignore[misc]


def test_empty_profiler_binds_only_target_serial():
    profiler = Profiler()
    options = profiler.to_scrcpy_options(SERIAL)

    assert options == ScrcpyOptions(serial=SERIAL)
    assert build_scrcpy_args(options) == [f"--serial={SERIAL}"]
    assert profiler == Profiler()


def test_single_profiler_compiles_for_two_devices_without_storing_serial():
    profiler = (
        Profiler.builder()
        .video(lambda v: v.max_size(1280).bit_rate("6M"))
        .window(lambda w: w.title("Shared Profile").mode(WindowMode.ALWAYS_ON_TOP))
        .build()
    )

    opt_a = profiler.to_scrcpy_options("device-a")
    opt_b = profiler.to_scrcpy_options("device-b")

    assert opt_a.serial == "device-a"
    assert opt_b.serial == "device-b"
    assert opt_a.model_dump(exclude={"serial"}) == opt_b.model_dump(exclude={"serial"})

    raw = profiler.to_json()
    assert "device-a" not in raw
    assert "device-b" not in raw
    assert "serial" not in json.loads(raw)


@pytest.mark.parametrize(
    "payload",
    [
        {"serial": SERIAL},
        {"record": "out.mp4"},
        {"push_target": "/sdcard/"},
        {"v4l2_sink": "/dev/video0"},
        {"raw_args": ["--no-audio"]},
        {"unknown": 123},
    ],
)
def test_profiler_rejects_fields_outside_safe_subset(payload):
    with pytest.raises(ValidationError):
        Profiler.model_validate(payload)


@pytest.mark.parametrize(
    ("model_cls", "payload"),
    [
        (DisplayConfig, {"id": 0, "serial": SERIAL}),
        (VirtualDisplayConfig, {"record": "x.mp4"}),
        (CameraConfig, {"id": "0"}),
        (CameraConfig, {"size": "1920x1080"}),
        (VideoConfig, {"video_encoder": "c2.android"}),
        (AudioConfig, {"push_target": "/sdcard"}),
        (WindowConfig, {"v4l2_sink": "/dev/video0"}),
        (DeviceConfig, {"otg": True}),
    ],
)
def test_group_configs_reject_unknown_fields(model_cls, payload):
    with pytest.raises(ValidationError):
        model_cls.model_validate(payload)


def test_display_and_virtual_display_are_mutually_exclusive():
    with pytest.raises(ValidationError, match="display and virtual_display"):
        Profiler(display=DisplayConfig(id=0), virtual_display=VirtualDisplayConfig())

    builder = (
        Profiler.builder().display(lambda d: d.id(0)).virtual_display(lambda v: v.default_size())
    )
    with pytest.raises(ValidationError, match="display and virtual_display"):
        builder.build()

    with pytest.raises(ValidationError, match="display and virtual_display"):
        Profiler.from_json('{"display": {"id": 0}, "virtual_display": {}}')


CAPTURE_SOURCES = {
    "display": DisplayConfig(id=0),
    "virtual_display": VirtualDisplayConfig(),
    "camera": CameraConfig(),
}


@pytest.mark.parametrize("names", [*combinations(CAPTURE_SOURCES, 2), tuple(CAPTURE_SOURCES)])
def test_only_one_capture_source_is_allowed(names):
    message = " and ".join(names)
    with pytest.raises(ValidationError, match=message):
        Profiler(**{name: CAPTURE_SOURCES[name] for name in names})
    with pytest.raises(ValidationError, match=message):
        Profiler.from_json(json.dumps({name: {} for name in names}))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"width": 1920},
        {"height": 1080},
        {"width": 0, "height": 1080},
        {"width": 1920, "height": 0},
        {"width": -1, "height": 1080},
        {"width": 1920, "height": -1},
        {"width": I32_MAX + 1, "height": 1080},
        {"width": 1920, "height": I32_MAX + 1},
        {"dpi": 0},
        {"dpi": -160},
        {"dpi": I32_MAX + 1},
        {"width": True, "height": 1080},
        {"dpi": True},
        {"dpi": "160"},
        {"ime_policy": "invalid"},
        {"destroy_content_on_close": "yes"},
        {"system_decorations": 1},
    ],
)
def test_virtual_display_validation_rejects_invalid_values(kwargs):
    with pytest.raises(ValidationError):
        VirtualDisplayConfig(**kwargs)


def test_virtual_display_accepts_positive_i32_boundaries():
    lo = VirtualDisplayConfig(width=1, height=1, dpi=1)
    hi = VirtualDisplayConfig(width=I32_MAX, height=I32_MAX, dpi=I32_MAX)
    assert lo.width == 1 and lo.height == 1 and lo.dpi == 1
    assert hi.width == I32_MAX and hi.height == I32_MAX and hi.dpi == I32_MAX


@pytest.mark.parametrize(
    ("model_cls", "kwargs"),
    [
        (DisplayConfig, {"id": -1}),
        (DisplayConfig, {"id": I32_MAX + 1}),
        (DisplayConfig, {"id": True}),
        (DisplayConfig, {"id": "0"}),
        (VideoConfig, {"enabled": "true"}),
        (VideoConfig, {"max_size": -1}),
        (VideoConfig, {"max_size": 65536}),
        (VideoConfig, {"max_size": True}),
        (VideoConfig, {"bit_rate": "010M"}),
        (VideoConfig, {"max_fps": -1}),
        (VideoConfig, {"codec": "mpeg4"}),
        (VideoConfig, {"buffer_ms": -1}),
        (VideoConfig, {"buffer_ms": 3_600_001}),
        (VideoConfig, {"orientation": 90}),
        (VideoConfig, {"orientation": "45"}),
        (CameraConfig, {"facing": "rear"}),
        (CameraConfig, {"aspect_ratio": "16:0"}),
        (CameraConfig, {"aspect_ratio": 1.6}),
        (AudioConfig, {"enabled": 1}),
        (AudioConfig, {"source": "line-in"}),
        (AudioConfig, {"codec": "mp3"}),
        (AudioConfig, {"bit_rate": -1}),
        (AudioConfig, {"buffer_ms": 3_600_001}),
        (AudioConfig, {"output_buffer_ms": 1001}),
        (AudioConfig, {"duplicate": "yes"}),
        (AudioConfig, {"required": 0}),
        (WindowConfig, {"mode": "fullscreen"}),  # strict=True rejects raw str in Python
        (WindowConfig, {"title": "bad\x00title"}),
        (WindowConfig, {"width": -1}),
        (WindowConfig, {"height": 65536}),
        (WindowConfig, {"x": 32768}),
        (WindowConfig, {"y": "center"}),
        (WindowConfig, {"borderless": "true"}),
        (WindowConfig, {"disable_screensaver": 1}),
        (DeviceConfig, {"stay_awake": "true"}),
        (DeviceConfig, {"turn_screen_off": 1}),
        (DeviceConfig, {"power_off_on_close": "false"}),
        (DeviceConfig, {"show_touches": 0}),
        (DeviceConfig, {"screen_off_timeout_s": -1}),
        (DeviceConfig, {"screen_off_timeout_s": SCREEN_OFF_MAX + 1}),
        (DeviceConfig, {"screen_off_timeout_s": True}),
    ],
)
def test_group_configs_enforce_strict_types_bounds_and_nul_rules(model_cls, kwargs):
    with pytest.raises(ValidationError):
        model_cls(**kwargs)


# ---------------------------------------------------------------------------
# Functional parent builder and standalone sub-builders
# ---------------------------------------------------------------------------


def test_named_preset_and_inline_lambda_compose_without_back_references():
    def balanced_video(v: VideoBuilder) -> VideoBuilder:
        return v.max_size(1600).bit_rate("8M").max_fps(60)

    builder = Profiler.builder()
    assert isinstance(builder, ProfilerBuilder)
    chained = builder.video(balanced_video).audio(lambda a: a.enabled(False))
    assert chained is builder

    with pytest.raises(ValueError, match="unknown profiler group"):
        builder.clear("unknown")  # type: ignore[arg-type]

    profiler = builder.build()
    assert profiler.video == VideoConfig(enabled=True, max_size=1600, bit_rate="8M", max_fps=60)
    assert profiler.audio == AudioConfig(enabled=False)

    for sub in (
        DisplayBuilder(),
        VirtualDisplayBuilder(),
        CameraBuilder(),
        VideoBuilder(),
        AudioBuilder(),
        WindowBuilder(),
        DeviceBuilder(),
    ):
        assert not hasattr(sub, "done")
        assert sub.build() is None


@pytest.mark.parametrize(
    "configure",
    [lambda v: VideoConfig(max_size=5), lambda v: VideoBuilder().max_size(5), lambda v: None],
)
def test_group_function_must_return_the_builder_it_was_given(configure):
    with pytest.raises(TypeError, match="video"):
        Profiler.builder().video(configure)


def test_atomic_multi_field_setters_and_error_isolation():
    vd = VirtualDisplayBuilder()
    vd.resolution(1920, 1080).dpi(160)
    assert vd.build() == VirtualDisplayConfig(width=1920, height=1080, dpi=160)

    # Size and DPI are set separately.
    vd.resolution(1280, 720)
    assert vd.build() == VirtualDisplayConfig(width=1280, height=720, dpi=160)
    vd.resolution(1280, 720).dpi(None)
    assert vd.build() == VirtualDisplayConfig(width=1280, height=720, dpi=None)

    # Invalid update leaves previous snapshot intact.
    with pytest.raises(ValidationError):
        vd.resolution(1920, None)
    assert vd.build() == VirtualDisplayConfig(width=1280, height=720, dpi=None)

    win = WindowBuilder()
    win.size(800, 600).position(0, "auto")
    assert win.build() == WindowConfig(width=800, height=600, x=0, y="auto")

    with pytest.raises(ValidationError):
        win.title("bad\x00title")
    assert win.build() == WindowConfig(width=800, height=600, x=0, y="auto")


def test_default_virtual_display_is_distinct_from_absent():
    absent = Profiler.builder().build()
    present_default = Profiler.builder().virtual_display(lambda v: v.default_size()).build()

    assert absent.virtual_display is None
    assert present_default.virtual_display == VirtualDisplayConfig()
    assert build_scrcpy_args(absent.to_scrcpy_options(SERIAL)) == [f"--serial={SERIAL}"]
    assert build_scrcpy_args(present_default.to_scrcpy_options(SERIAL)) == [
        "--new-display",
        f"--serial={SERIAL}",
    ]


def test_default_size_keeps_the_other_virtual_display_settings():
    builder = VirtualDisplayBuilder().resolution(1920, 1080).dpi(160).ime_policy("hide")

    assert builder.default_size().build() == VirtualDisplayConfig(ime_policy="hide")


def test_to_builder_and_post_build_edits_do_not_mutate_snapshots():
    builder = (
        Profiler.builder()
        .video(lambda v: v.max_size(1600).bit_rate("8M"))
        .window(lambda w: w.title("Original").mode(WindowMode.NORMAL))
    )
    first = builder.build()

    # Mutating the original builder after build does not alter `first`.
    builder.window(lambda w: w.title("Mutated"))
    assert first.window is not None
    assert first.window.title == "Original"

    # Editing through `to_builder()` preserves video and leaves `first` unchanged.
    edited = (
        first.to_builder().window(lambda w: w.title("Override").mode(WindowMode.FULLSCREEN)).build()
    )
    assert edited.video == first.video
    assert edited.window == WindowConfig(title="Override", mode=WindowMode.FULLSCREEN)
    assert first.window == WindowConfig(title="Original", mode=WindowMode.NORMAL)


def test_clear_and_reset_allow_switching_from_physical_to_virtual_display():
    original = (
        Profiler.builder().display(lambda d: d.id(2)).audio(lambda a: a.enabled(False)).build()
    )

    # Without clearing `display`, adding `virtual_display` fails at build().
    with pytest.raises(ValidationError, match="display and virtual_display"):
        original.to_builder().virtual_display(lambda v: v.resolution(1920, 1080).dpi(160)).build()

    # Using parent .clear("display") removes only `display`.
    switched_via_clear = (
        original.to_builder()
        .clear("display")
        .virtual_display(lambda v: v.resolution(1920, 1080).dpi(160))
        .build()
    )
    assert switched_via_clear.display is None
    assert switched_via_clear.virtual_display == VirtualDisplayConfig(
        width=1920, height=1080, dpi=160
    )
    assert switched_via_clear.audio == AudioConfig(enabled=False)
    assert original.display == DisplayConfig(id=2)

    # Using sub-builder .reset() also removes only `display`.
    switched_via_reset = (
        original.to_builder()
        .display(lambda d: d.reset())
        .virtual_display(lambda v: v.default_size())
        .build()
    )
    assert switched_via_reset.display is None
    assert switched_via_reset.virtual_display == VirtualDisplayConfig()
    assert switched_via_reset.audio == AudioConfig(enabled=False)


# ---------------------------------------------------------------------------
# Decorator chain compilation (isolated and default chain)
# ---------------------------------------------------------------------------


def test_display_decorator_isolation_and_explicit_zero():
    decorator = DisplayOptionsDecorator(BaseOptionsCompiler())
    profiler = Profiler(display=DisplayConfig(id=0), audio=AudioConfig(enabled=False))
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))

    assert seed == {"serial": SERIAL}
    assert options == ScrcpyOptions(serial=SERIAL, display_id=0)
    assert build_scrcpy_args(options) == ["--display-id=0", f"--serial={SERIAL}"]


@pytest.mark.parametrize(
    ("config", "expected_args"),
    [
        (VirtualDisplayConfig(), ["--new-display", f"--serial={SERIAL}"]),
        (
            VirtualDisplayConfig(width=1280, height=720),
            ["--new-display=1280x720", f"--serial={SERIAL}"],
        ),
        (VirtualDisplayConfig(dpi=160), ["--new-display=/160", f"--serial={SERIAL}"]),
        (
            VirtualDisplayConfig(width=1920, height=1080, dpi=160),
            ["--new-display=1920x1080/160", f"--serial={SERIAL}"],
        ),
        (
            VirtualDisplayConfig(
                destroy_content_on_close=False,
                system_decorations=False,
                ime_policy="fallback",
            ),
            [
                "--display-ime-policy=fallback",
                "--new-display",
                "--no-vd-destroy-content",
                "--no-vd-system-decorations",
                f"--serial={SERIAL}",
            ],
        ),
        (
            VirtualDisplayConfig(flex=True),
            ["--flex-display", "--new-display", "--render-fit=letterbox", f"--serial={SERIAL}"],
        ),
    ],
)
def test_virtual_display_decorator_isolation(config, expected_args):
    decorator = VirtualDisplayOptionsDecorator(BaseOptionsCompiler())
    profiler = Profiler(virtual_display=config, device=DeviceConfig(stay_awake=True))
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))

    assert seed == {"serial": SERIAL}
    assert build_scrcpy_args(options) == expected_args


@pytest.mark.parametrize(
    ("config", "expected_args"),
    [
        (CameraConfig(), [f"--serial={SERIAL}", "--video-source=camera"]),
        (
            CameraConfig(facing="external"),
            ["--camera-facing=external", f"--serial={SERIAL}", "--video-source=camera"],
        ),
        (
            CameraConfig(aspect_ratio="sensor"),
            ["--camera-ar=sensor", f"--serial={SERIAL}", "--video-source=camera"],
        ),
    ],
)
def test_camera_decorator_isolation(config, expected_args):
    decorator = CameraOptionsDecorator(BaseOptionsCompiler())
    profiler = Profiler(camera=config, audio=AudioConfig(enabled=False))
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))

    assert seed == {"serial": SERIAL}
    assert build_scrcpy_args(options) == expected_args


def test_camera_compiles_in_the_default_chain_and_survives_json():
    profiler = (
        Profiler.builder()
        .camera(lambda c: c.facing("front").aspect_ratio("16:9"))
        .video(lambda v: v.max_size(1280).orientation("90"))
        .build()
    )

    assert Profiler.from_json(profiler.to_json()) == profiler
    assert build_scrcpy_args(profiler.to_scrcpy_options(SERIAL)) == [
        "--camera-ar=16:9",
        "--camera-facing=front",
        "--max-size=1280",
        "--orientation=90",
        f"--serial={SERIAL}",
        "--video-source=camera",
    ]


def test_orientation_applies_to_a_display_and_keeps_an_explicit_zero():
    builder = Profiler.builder().display(lambda d: d.id(0)).video(lambda v: v.orientation("0"))

    assert build_scrcpy_args(builder.to_scrcpy_options(SERIAL)) == [
        "--display-id=0",
        "--orientation=0",
        f"--serial={SERIAL}",
    ]
    builder.video(lambda v: v.enabled(False))
    assert build_scrcpy_args(builder.to_scrcpy_options(SERIAL)) == [
        "--display-id=0",
        "--no-video",
        f"--serial={SERIAL}",
    ]


def test_video_decorator_enabled_disabled_and_reenable():
    decorator = VideoOptionsDecorator(BaseOptionsCompiler())

    # Enabled with all fields including explicit zero values.
    zero_profiler = Profiler(
        video=VideoConfig(
            enabled=True,
            max_size=0,
            bit_rate=0,
            max_fps=0,
            codec="h265",
            buffer_ms=0,
        )
    )
    seed: dict[str, Any] = {"serial": SERIAL}
    options = ScrcpyOptions.model_validate(decorator.compile(zero_profiler, seed))
    assert seed == {"serial": SERIAL}
    assert options == ScrcpyOptions(
        serial=SERIAL,
        max_size=0,
        video_bit_rate=0,
        max_fps=0,
        video_codec="h265",
        video_buffer=0,
    )
    assert build_scrcpy_args(options) == [
        "--max-fps=0.0",
        "--max-size=0",
        f"--serial={SERIAL}",
        "--video-bit-rate=0",
        "--video-buffer=0",
        "--video-codec=h265",
    ]

    # Disabled retains tuning values in data/JSON but emits only --no-video.
    disabled = (
        Profiler.builder()
        .video(lambda v: v.max_size(1600).bit_rate("8M").max_fps(60).enabled(False))
        .build()
    )
    assert disabled.video == VideoConfig(enabled=False, max_size=1600, bit_rate="8M", max_fps=60)
    assert build_scrcpy_args(disabled.to_scrcpy_options(SERIAL)) == [
        "--no-video",
        f"--serial={SERIAL}",
    ]

    # Re-enabling via to_builder() restores the full video options without mutating original.
    reenabled = disabled.to_builder().video(lambda v: v.enabled(True)).build()
    assert build_scrcpy_args(reenabled.to_scrcpy_options(SERIAL)) == [
        "--max-fps=60.0",
        "--max-size=1600",
        f"--serial={SERIAL}",
        "--video-bit-rate=8M",
    ]
    assert disabled.video.enabled is False


def test_audio_decorator_enabled_disabled_and_zero_values():
    decorator = AudioOptionsDecorator(BaseOptionsCompiler())

    full = Profiler(
        audio=AudioConfig(
            enabled=True,
            source="playback",
            codec="opus",
            bit_rate="128K",
            buffer_ms=0,
            output_buffer_ms=0,
            duplicate=True,
            required=True,
        )
    )
    seed: dict[str, Any] = {"serial": SERIAL}
    options = ScrcpyOptions.model_validate(decorator.compile(full, seed))
    assert seed == {"serial": SERIAL}
    assert options == ScrcpyOptions(
        serial=SERIAL,
        audio_source="playback",
        audio_codec="opus",
        audio_bit_rate="128K",
        audio_buffer=0,
        audio_output_buffer=0,
        audio_dup=True,
        require_audio=True,
    )
    assert build_scrcpy_args(options) == [
        "--audio-bit-rate=128K",
        "--audio-buffer=0",
        "--audio-codec=opus",
        "--audio-dup",
        "--audio-output-buffer=0",
        "--audio-source=playback",
        "--require-audio",
        f"--serial={SERIAL}",
    ]

    # Disabled retains tuning fields in data & JSON but emits only --no-audio.
    disabled = (
        Profiler.builder()
        .audio(lambda a: a.codec("opus").bit_rate("128K").duplicate(True).enabled(False))
        .build()
    )
    assert build_scrcpy_args(disabled.to_scrcpy_options(SERIAL)) == [
        "--no-audio",
        f"--serial={SERIAL}",
    ]
    raw = json.loads(disabled.to_json())
    assert raw["audio"]["enabled"] is False
    assert raw["audio"]["codec"] == "opus"
    assert raw["audio"]["bit_rate"] == "128K"
    assert raw["audio"]["duplicate"] is True


@pytest.mark.parametrize(
    ("mode", "expected_mode_flag"),
    [
        (WindowMode.NORMAL, None),
        (WindowMode.ALWAYS_ON_TOP, "--always-on-top"),
        (WindowMode.FULLSCREEN, "--fullscreen"),
    ],
)
def test_window_decorator_modes(mode, expected_mode_flag):
    decorator = WindowOptionsDecorator(BaseOptionsCompiler())
    profiler = Profiler(window=WindowConfig(mode=mode))
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))
    assert seed == {"serial": SERIAL}
    args = build_scrcpy_args(options)
    expected = (
        [f"--serial={SERIAL}"]
        if expected_mode_flag is None
        else sorted([expected_mode_flag, f"--serial={SERIAL}"])
    )
    assert args == expected


def test_window_decorator_title_geometry_and_switches():
    decorator = WindowOptionsDecorator(BaseOptionsCompiler())
    profiler = (
        Profiler.builder()
        .window(
            lambda w: (
                w.title("My Phone: Work (1)")
                .size(0, 720)
                .position(0, "auto")
                .borderless(True)
                .disable_screensaver(True)
            )
        )
        .build()
    )
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))
    assert seed == {"serial": SERIAL}
    assert build_scrcpy_args(options) == [
        "--disable-screensaver",
        f"--serial={SERIAL}",
        "--window-borderless",
        "--window-height=720",
        "--window-title=My Phone: Work (1)",
        "--window-width=0",
        "--window-x=0",
        "--window-y=auto",
    ]


def test_device_decorator_policies_and_zero_timeout():
    decorator = DeviceOptionsDecorator(BaseOptionsCompiler())
    profiler = (
        Profiler.builder()
        .device(
            lambda d: (
                d.stay_awake()
                .turn_screen_off()
                .power_off_on_close()
                .show_touches()
                .screen_off_timeout_s(0)
            )
        )
        .build()
    )
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(decorator.compile(profiler, seed))
    assert seed == {"serial": SERIAL}
    assert options == ScrcpyOptions(
        serial=SERIAL,
        stay_awake=True,
        turn_screen_off=True,
        power_off_on_close=True,
        show_touches=True,
        screen_off_timeout=0,
    )
    assert build_scrcpy_args(options) == [
        "--power-off-on-close",
        "--screen-off-timeout=0",
        f"--serial={SERIAL}",
        "--show-touches",
        "--stay-awake",
        "--turn-screen-off",
    ]


def test_keep_active_is_off_until_it_is_asked_for():
    assert DeviceConfig().keep_active is False
    profiler = Profiler.builder().device(lambda d: d.keep_active()).build()
    args = build_scrcpy_args(profiler.to_scrcpy_options(SERIAL))
    assert args == ["--keep-active", f"--serial={SERIAL}"]


@pytest.mark.parametrize("size", [{"width": 800, "height": 600}, {"width": 800}, {"height": 600}])
def test_a_flexible_display_refuses_a_window_size(size):
    # scrcpy would end at once: its window and the display would each want to set the size.
    flexible = VirtualDisplayConfig(flex=True)
    with pytest.raises(ValidationError, match="window size"):
        Profiler(virtual_display=flexible, window=WindowConfig(**size))
    Profiler(virtual_display=flexible, window=WindowConfig(title="Chrome"))
    Profiler(virtual_display=VirtualDisplayConfig(), window=WindowConfig(**size))


def test_default_compiler_and_custom_compiler_injection():
    class KeepActiveDecorator(OptionsDecorator):
        def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
            options["keep_active"] = True

    profiler = (
        Profiler.builder().display(lambda d: d.id(0)).window(lambda w: w.title("Desk")).build()
    )
    custom: OptionsCompiler = KeepActiveDecorator(build_options_compiler())

    custom_opts = profiler.to_scrcpy_options(SERIAL, compiler=custom)
    default_opts = profiler.to_scrcpy_options(SERIAL, compiler=DEFAULT_OPTIONS_COMPILER)
    builder_custom_opts = profiler.to_builder().to_scrcpy_options(SERIAL, compiler=custom)

    assert custom_opts.keep_active is True
    assert custom_opts.window_title == "Desk"
    assert builder_custom_opts == custom_opts
    assert default_opts.keep_active is False
    assert default_opts.window_title == "Desk"
    assert profiler.window is not None
    assert profiler.window.title == "Desk"


def test_wrapping_compiler_sees_and_overrides_what_the_groups_set():
    seen: list[dict[str, Any]] = []

    class MaxSizeLimit(OptionsDecorator):
        def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
            seen.append(dict(options))
            options["max_size"] = min(options["max_size"], 800)

    profiler = Profiler.builder().video(lambda v: v.max_size(1600).max_fps(60)).build()

    options = profiler.to_scrcpy_options(SERIAL, compiler=MaxSizeLimit(build_options_compiler()))

    assert seen == [{"serial": SERIAL, "max_size": 1600, "max_fps": 60}]
    assert options == ScrcpyOptions(serial=SERIAL, max_size=800, max_fps=60)


def test_what_a_wrapping_compiler_sets_is_validated():
    class InvalidMaxSize(OptionsDecorator):
        def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
            options["max_size"] = -1

    with pytest.raises(ValidationError, match="max_size"):
        Profiler().to_scrcpy_options(SERIAL, compiler=InvalidMaxSize(build_options_compiler()))


# ---------------------------------------------------------------------------
# JSON serialization and strict reconstruction
# ---------------------------------------------------------------------------


def test_full_configuration_json_round_trip_produces_identical_options_and_args():
    original = (
        Profiler.builder()
        .virtual_display(
            lambda v: (
                v.resolution(1920, 1080)
                .dpi(160)
                .destroy_content_on_close(False)
                .system_decorations(False)
                .ime_policy("fallback")
            )
        )
        .video(lambda v: v.max_size(1600).bit_rate("8M").max_fps(60).codec("h264").buffer_ms(50))
        .audio(
            lambda a: (
                a.source("playback")
                .codec("opus")
                .bit_rate("128K")
                .buffer_ms(40)
                .output_buffer_ms(10)
                .duplicate(True)
                .required(True)
            )
        )
        .window(
            lambda w: (
                w.mode(WindowMode.ALWAYS_ON_TOP)
                .title("Work Desk")
                .size(1280, 720)
                .position(100, "auto")
                .borderless(True)
                .disable_screensaver(True)
            )
        )
        .device(
            lambda d: (
                d.stay_awake()
                .turn_screen_off()
                .power_off_on_close()
                .show_touches()
                .screen_off_timeout_s(300)
            )
        )
        .build()
    )

    raw = original.to_json()
    parsed = json.loads(raw)
    assert "display" not in parsed  # exclude_none omits absent groups
    assert "serial" not in parsed
    assert parsed["window"]["mode"] == "always_on_top"

    restored = Profiler.from_json(raw)
    assert restored == original
    assert restored.window is not None
    assert restored.window.mode is WindowMode.ALWAYS_ON_TOP

    expected_args = [
        "--always-on-top",
        "--audio-bit-rate=128K",
        "--audio-buffer=40",
        "--audio-codec=opus",
        "--audio-dup",
        "--audio-output-buffer=10",
        "--audio-source=playback",
        "--disable-screensaver",
        "--display-ime-policy=fallback",
        "--max-fps=60.0",
        "--max-size=1600",
        "--new-display=1920x1080/160",
        "--no-vd-destroy-content",
        "--no-vd-system-decorations",
        "--power-off-on-close",
        "--require-audio",
        "--screen-off-timeout=300",
        f"--serial={SERIAL}",
        "--show-touches",
        "--stay-awake",
        "--turn-screen-off",
        "--video-bit-rate=8M",
        "--video-buffer=50",
        "--video-codec=h264",
        "--window-borderless",
        "--window-height=720",
        "--window-title=Work Desk",
        "--window-width=1280",
        "--window-x=100",
        "--window-y=auto",
    ]

    opt_original = original.to_scrcpy_options(SERIAL)
    opt_restored = restored.to_scrcpy_options(SERIAL)
    assert opt_restored == opt_original
    assert build_scrcpy_args(opt_original) == expected_args
    assert build_scrcpy_args(opt_restored) == expected_args


def test_present_default_virtual_display_and_disabled_groups_survive_json_round_trip():
    original = (
        Profiler.builder()
        .virtual_display(lambda v: v.default_size())
        .video(lambda v: v.max_size(1024).bit_rate("2M").enabled(False))
        .audio(lambda a: a.codec("aac").bit_rate("96K").duplicate(True).enabled(False))
        .build()
    )

    raw = original.to_json()
    restored = Profiler.from_json(raw)

    assert restored == original
    assert restored.virtual_display == VirtualDisplayConfig()
    assert restored.video == VideoConfig(enabled=False, max_size=1024, bit_rate="2M")
    assert restored.audio == AudioConfig(enabled=False, codec="aac", bit_rate="96K", duplicate=True)
    assert build_scrcpy_args(restored.to_scrcpy_options(SERIAL)) == [
        "--new-display",
        "--no-audio",
        "--no-video",
        f"--serial={SERIAL}",
    ]


@pytest.mark.parametrize(
    "raw_json",
    [
        '{"serial": "1A2B3C4D"}',
        '{"video": {"record": "a.mp4"}}',
        '{"video": {"enabled": "true"}}',
        '{"display": {"id": "0"}}',
        '{"display": {"id": true}}',
        '{"window": {"mode": "maximized"}}',
        '{"window": {"title": "bad\\u0000title"}}',
        '{"display": {"id": 0}, "virtual_display": {}}',
        '{"virtual_display": {"width": 1920}}',
    ],
)
def test_from_json_rejects_invalid_and_unknown_data(raw_json):
    with pytest.raises(ValidationError):
        Profiler.from_json(raw_json)


def test_profiler_build_serialize_and_compile_are_pure(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Profiler operations must not touch tools, processes, or filesystem")

    for name in ("resolve", "exists", "is_file", "stat", "open"):
        monkeypatch.setattr(Path, name, forbidden)
    monkeypatch.setattr(shutil, "which", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)

    profiler = (
        Profiler.builder()
        .display(lambda d: d.id(0))
        .video(lambda v: v.max_size(1600).bit_rate("8M").max_fps(60))
        .window(lambda w: w.mode(WindowMode.ALWAYS_ON_TOP).title("Pure"))
        .build()
    )
    restored = Profiler.from_json(profiler.to_json())
    options = restored.to_scrcpy_options(SERIAL)
    assert options.serial == SERIAL
    assert options.display_id == 0
    assert options.always_on_top is True
