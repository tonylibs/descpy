"""Unit tests for the grouped scrcpy Profiler domain layer (ADR-0010)."""

import json
import shutil
import subprocess
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from descpy_api.domain.apps.options import StartAppDecorator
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
    OptionsPipeline,
    Preset,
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
from descpy_api.domain.templates.entities import OnOpen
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


# One config per group that differs from the defaults.
GROUP_CONFIGS: dict[str, BaseModel] = {
    "display": DisplayConfig(id=1),
    "virtual_display": VirtualDisplayConfig(dpi=160),
    "camera": CameraConfig(facing="front"),
    "video": VideoConfig(max_size=1600),
    "audio": AudioConfig(enabled=False),
    "window": WindowConfig(title="Phone"),
    "device": DeviceConfig(stay_awake=True),
}


@pytest.mark.parametrize(("group", "config"), GROUP_CONFIGS.items())
def test_every_group_method_takes_its_config(group, config):
    builder = Profiler.builder()

    assert getattr(builder, group)(config) is builder
    assert builder.build() == Profiler(**{group: config})


def test_configs_and_functions_compose():
    def balanced_video(v: VideoBuilder) -> VideoBuilder:
        return v.max_size(1600).bit_rate("8M")

    profiler = (
        Profiler.builder()
        .display(DisplayConfig(id=1))
        .video(balanced_video)
        .audio(AudioConfig(enabled=False))
        .audio(lambda a: a.codec("opus"))
        .build()
    )

    assert profiler == Profiler(
        display=DisplayConfig(id=1),
        video=VideoConfig(max_size=1600, bit_rate="8M"),
        audio=AudioConfig(enabled=False, codec="opus"),
    )


def test_a_config_replaces_what_the_group_had():
    builder = Profiler.builder().video(lambda v: v.max_size(1600).bit_rate("8M"))

    assert builder.video(VideoConfig(max_fps=30)).build().video == VideoConfig(max_fps=30)


@pytest.mark.parametrize(
    ("group", "value"),
    [
        *((g, c) for g in GROUP_CONFIGS for other, c in GROUP_CONFIGS.items() if other != g),
        *((g, value) for g in GROUP_CONFIGS for value in (None, {}, "8M", VideoConfig)),
    ],
)
def test_a_group_method_refuses_anything_but_its_config_or_a_function(group, value):
    builder = Profiler.builder()

    with pytest.raises(TypeError, match=rf"^{group} takes"):
        getattr(builder, group)(value)
    assert builder.build() == Profiler()


def test_builders_only_mark_what_was_configured_as_set():
    video = VideoBuilder().max_size(1600)
    assert video.build().model_fields_set == {"max_size"}
    # A value counts as set even if it is the default.
    assert video.enabled(True).max_fps(None).build().model_fields_set == {
        "max_size",
        "enabled",
        "max_fps",
    }
    assert video.reset().bit_rate("8M").build().model_fields_set == {"bit_rate"}

    copied = Profiler(video=VideoConfig(max_fps=30)).to_builder().video(lambda v: v.max_size(800))
    assert copied.build().video.model_fields_set == {"max_fps", "max_size"}

    builder = Profiler.builder().video(lambda v: v.max_size(1600))
    builder.video(VideoConfig(codec="h265")).video(lambda v: v.max_fps(30))
    assert builder.build().video.model_fields_set == {"codec", "max_fps"}


# ---------------------------------------------------------------------------
# Presets and merging
# ---------------------------------------------------------------------------


def test_presets_configure_several_groups_in_order():
    def low_bandwidth(p: ProfilerBuilder) -> ProfilerBuilder:
        return p.video(VideoConfig(max_size=1024, bit_rate="2M")).audio(AudioConfig(enabled=False))

    def floating_window(p: ProfilerBuilder) -> ProfilerBuilder:
        return (
            p.window(WindowConfig(mode=WindowMode.ALWAYS_ON_TOP))
            .device(DeviceConfig(stay_awake=True))
            .video(lambda v: v.max_size(800))
        )

    presets: list[Preset] = [low_bandwidth, floating_window]
    builder = Profiler.builder()

    assert builder.apply(*presets) is builder
    assert builder.build() == Profiler(
        video=VideoConfig(max_size=800, bit_rate="2M"),
        audio=AudioConfig(enabled=False),
        window=WindowConfig(mode=WindowMode.ALWAYS_ON_TOP),
        device=DeviceConfig(stay_awake=True),
    )
    swapped = Profiler.builder().apply(floating_window, low_bandwidth).build()
    assert swapped.video == VideoConfig(max_size=1024, bit_rate="2M")


def test_apply_without_presets_changes_nothing():
    assert Profiler.builder().apply().build() == Profiler()


@pytest.mark.parametrize(
    "preset", [lambda p: None, lambda p: ProfilerBuilder(), lambda p: p.build()]
)
def test_a_preset_must_return_the_builder_it_was_given(preset):
    with pytest.raises(TypeError, match="preset"):
        Profiler.builder().apply(preset)


def test_merge_changes_only_the_fields_that_the_override_sets():
    base = Profiler(
        video=VideoConfig(enabled=False, max_size=1600, bit_rate="8M", max_fps=60),
        audio=AudioConfig(enabled=True, codec="opus"),
        window=WindowConfig(title="Phone"),
    )
    override = Profiler(
        video=VideoConfig(max_fps=30),
        audio=AudioConfig(enabled=False),
        device=DeviceConfig(stay_awake=True),
    )
    before = (base.model_copy(deep=True), override.model_copy(deep=True))

    assert base.merge(override) == Profiler(
        video=VideoConfig(enabled=False, max_size=1600, bit_rate="8M", max_fps=30),
        audio=AudioConfig(enabled=False, codec="opus"),
        window=WindowConfig(title="Phone"),
        device=DeviceConfig(stay_awake=True),
    )
    assert (base, override) == before


def test_merge_with_an_empty_profiler_changes_nothing():
    profiler = Profiler(display=DisplayConfig(id=2), video=VideoConfig(max_size=1600))

    assert profiler.merge(Profiler()) == profiler
    assert Profiler().merge(profiler) == profiler


def test_merging_none_clears_a_field():
    base = Profiler(video=VideoConfig(max_size=1600, bit_rate="8M"))

    merged = base.merge(Profiler(video=VideoConfig(max_size=None)))

    assert merged.video == VideoConfig(bit_rate="8M")


@pytest.mark.parametrize(
    "make_override",
    [
        lambda: Profiler.builder().video(lambda v: v.max_size(800).max_fps(30)).build(),
        lambda: (
            Profiler(video=VideoConfig(max_size=800))
            .to_builder()
            .video(lambda v: v.max_fps(30))
            .build()
        ),
        lambda: Profiler.from_json('{"video": {"max_size": 800, "max_fps": 30}}'),
        lambda: Profiler(video=VideoConfig(max_size=800)).merge(
            Profiler(video=VideoConfig(max_fps=30))
        ),
    ],
    ids=["builder", "to_builder", "json", "merged"],
)
def test_an_override_keeps_defaults_out_however_it_was_made(make_override):
    base = Profiler(video=VideoConfig(enabled=False, max_size=1600, bit_rate="8M"))

    merged = base.merge(make_override())

    assert merged.video == VideoConfig(enabled=False, max_size=800, bit_rate="8M", max_fps=30)


@pytest.mark.parametrize("new", CAPTURE_SOURCES)
@pytest.mark.parametrize("old", CAPTURE_SOURCES)
def test_merging_another_capture_source_replaces_the_old_one(old, new):
    audio = AudioConfig(enabled=False)
    base = Profiler(**{old: GROUP_CONFIGS[old]}, audio=audio)

    merged = base.merge(Profiler(**{new: GROUP_CONFIGS[new]}))

    assert merged == Profiler(**{new: GROUP_CONFIGS[new]}, audio=audio)


def test_merging_the_same_capture_source_keeps_its_other_fields():
    base = Profiler(
        virtual_display=VirtualDisplayConfig(width=1920, height=1080, ime_policy="hide")
    )

    merged = base.merge(Profiler(virtual_display=VirtualDisplayConfig(dpi=160)))

    assert merged.virtual_display == VirtualDisplayConfig(
        width=1920, height=1080, dpi=160, ime_policy="hide"
    )


def test_a_merge_is_validated():
    base = Profiler(virtual_display=VirtualDisplayConfig(width=1920, height=1080, dpi=160))
    # Valid on its own, because the height isn't set either.
    no_width = Profiler(virtual_display=VirtualDisplayConfig(width=None))
    with pytest.raises(ValidationError, match="width and height"):
        base.merge(no_width)

    flexible = Profiler(virtual_display=VirtualDisplayConfig(flex=True))
    with pytest.raises(ValidationError, match="window size"):
        flexible.merge(Profiler(window=WindowConfig(width=800)))


@pytest.mark.parametrize("override", [None, {}, VideoConfig(), ProfilerBuilder()])
def test_merge_takes_only_a_profiler(override):
    with pytest.raises(TypeError, match="Profiler"):
        Profiler().merge(override)


# ---------------------------------------------------------------------------
# Capture sources: factories and switching
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("factory", "kwargs", "expected"),
    [
        ("for_display", {}, Profiler(display=DisplayConfig(id=0))),
        ("for_display", {"id": 2}, Profiler(display=DisplayConfig(id=2))),
        ("for_virtual_display", {}, Profiler(virtual_display=VirtualDisplayConfig())),
        (
            "for_virtual_display",
            {"width": 1920, "height": 1080, "dpi": 160},
            Profiler(virtual_display=VirtualDisplayConfig(width=1920, height=1080, dpi=160)),
        ),
        (
            "for_virtual_display",
            {"dpi": 160},
            Profiler(virtual_display=VirtualDisplayConfig(dpi=160)),
        ),
        ("for_camera", {}, Profiler(camera=CameraConfig())),
        (
            "for_camera",
            {"facing": "front", "aspect_ratio": "16:9"},
            Profiler(camera=CameraConfig(facing="front", aspect_ratio="16:9")),
        ),
    ],
)
def test_factories_start_a_builder_with_a_capture_source(factory, kwargs, expected):
    builder = getattr(Profiler, factory)(**kwargs)

    assert isinstance(builder, ProfilerBuilder)
    assert builder.build() == expected
    chained = builder.audio(AudioConfig(enabled=False)).build()
    assert chained == expected.merge(Profiler(audio=AudioConfig(enabled=False)))


def test_factories_leave_out_what_was_not_given():
    # Or merging the profile would clear these fields.
    assert Profiler.for_virtual_display(dpi=160).build().virtual_display.model_fields_set == {"dpi"}
    assert Profiler.for_virtual_display().build().virtual_display.model_fields_set == set()
    assert Profiler.for_camera(facing="back").build().camera.model_fields_set == {"facing"}


def test_for_display_names_the_main_display_in_a_merge():
    base = Profiler(display=DisplayConfig(id=2), audio=AudioConfig(enabled=False))

    merged = base.merge(Profiler.for_display().build())

    assert merged == Profiler(display=DisplayConfig(id=0), audio=AudioConfig(enabled=False))


def test_factories_validate_their_arguments():
    with pytest.raises(ValidationError):
        Profiler.for_display(id=-1)
    with pytest.raises(ValidationError, match="width and height"):
        Profiler.for_virtual_display(width=1920)
    with pytest.raises(ValidationError):
        Profiler.for_camera(facing="rear")  # type: ignore[arg-type]


@pytest.mark.parametrize("old", CAPTURE_SOURCES)
def test_clear_source_allows_switching_to_any_other(old):
    audio = AudioConfig(enabled=False)
    original = Profiler(**{old: GROUP_CONFIGS[old]}, audio=audio)
    builder = original.to_builder()

    assert builder.clear_source() is builder
    assert builder.build() == Profiler(audio=audio)
    switched = builder.camera(CameraConfig(facing="back")).build()

    assert switched == Profiler(camera=CameraConfig(facing="back"), audio=audio)
    assert original == Profiler(**{old: GROUP_CONFIGS[old]}, audio=audio)


def test_clear_source_without_a_source_changes_nothing():
    profiler = Profiler(video=VideoConfig(max_size=1600))

    assert profiler.to_builder().clear_source().build() == profiler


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
# Options pipeline
# ---------------------------------------------------------------------------


def test_default_pipeline_compiles_like_the_default_compiler():
    profiler = Profiler(
        **{n: c for n, c in GROUP_CONFIGS.items() if n not in ("display", "camera")}
    )

    piped = profiler.to_scrcpy_options(SERIAL, compiler=OptionsPipeline.default())

    assert piped == profiler.to_scrcpy_options(SERIAL)


def test_empty_pipeline_runs_only_the_steps_that_were_added():
    profiler = Profiler(display=DisplayConfig(id=0), audio=AudioConfig(enabled=False))
    empty = OptionsPipeline.empty()

    only_display = profiler.to_scrcpy_options(SERIAL, compiler=empty.use(DisplayOptionsDecorator))

    assert only_display == ScrcpyOptions(serial=SERIAL, display_id=0)
    assert profiler.to_scrcpy_options(SERIAL, compiler=empty) == ScrcpyOptions(serial=SERIAL)


def test_hook_overrides_an_option_and_leaves_the_other_pipelines_alone():
    profiler = Profiler(video=VideoConfig(max_size=1600))
    default = OptionsPipeline.default()

    limited = default.hook(lambda p, opts: opts.update(max_size=800))

    assert profiler.to_scrcpy_options(SERIAL, compiler=limited).max_size == 800
    assert profiler.to_scrcpy_options(SERIAL, compiler=default).max_size == 1600
    assert profiler.to_scrcpy_options(SERIAL, compiler=OptionsPipeline.default()).max_size == 1600


def test_pipeline_composes_decorators_factories_and_hooks():
    profiler = Profiler(display=DisplayConfig(id=0), window=WindowConfig(title="App"))
    pipeline = (
        OptionsPipeline.default()
        .use(lambda c: StartAppDecorator(c, "com.example.app", OnOpen.RESUME))
        .hook(lambda p, opts: opts.update(stay_awake=True))
    )
    seed: dict[str, Any] = {"serial": SERIAL}

    options = ScrcpyOptions.model_validate(pipeline.compile(profiler, seed))

    assert seed == {"serial": SERIAL}
    assert build_scrcpy_args(options) == [
        "--display-id=0",
        f"--serial={SERIAL}",
        "--start-app=com.example.app",
        "--stay-awake",
        "--window-title=App",
    ]


def test_the_last_step_runs_last_and_sees_the_profiler():
    seen: list[tuple[Profiler, object]] = []

    def record_and_set(size: int):
        def hook(profiler: Profiler, options: dict[str, Any]) -> None:
            seen.append((profiler, options.get("max_size")))
            options["max_size"] = size

        return hook

    profiler = Profiler(video=VideoConfig(max_size=1600))
    pipeline = OptionsPipeline.default().hook(record_and_set(800)).hook(record_and_set(400))

    assert profiler.to_scrcpy_options(SERIAL, compiler=pipeline).max_size == 400
    assert seen == [(profiler, 1600), (profiler, 800)]


def test_pipeline_wraps_any_compiler():
    compiler = DisplayOptionsDecorator(BaseOptionsCompiler())
    profiler = Profiler(display=DisplayConfig(id=3), audio=AudioConfig(enabled=False))

    options = profiler.to_scrcpy_options(SERIAL, compiler=OptionsPipeline(compiler))

    assert options == ScrcpyOptions(serial=SERIAL, display_id=3)


@pytest.mark.parametrize(
    "step",
    [
        None,
        "display",
        DisplayOptionsDecorator(BaseOptionsCompiler()),  # an object, not its class
        lambda c: None,
        lambda c: DisplayOptionsDecorator,
        lambda c: {"max_size": 800},
    ],
)
def test_pipeline_refuses_a_step_that_makes_no_compiler(step):
    with pytest.raises(TypeError, match="a pipeline"):
        OptionsPipeline.default().use(step)


def test_pipeline_refuses_a_hook_that_is_no_function():
    with pytest.raises(TypeError, match="a pipeline hook"):
        OptionsPipeline.default().hook({"max_size": 800})  # type: ignore[arg-type]


@pytest.mark.parametrize("change", [{"max_size": -1}, {"no_such_option": True}])
def test_what_a_hook_sets_is_validated(change):
    pipeline = OptionsPipeline.default().hook(lambda p, opts: opts.update(change))

    with pytest.raises(ValidationError, match=next(iter(change))):
        Profiler().to_scrcpy_options(SERIAL, compiler=pipeline)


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
