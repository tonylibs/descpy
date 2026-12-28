"""What the choices of a template mean, and the rules for its name."""

from dataclasses import replace

import pytest
from pydantic import ValidationError

from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.apps.options import app_options
from descpy_api.domain.errors import TemplateNameTakenError
from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE,
    Keyboard,
    OnClose,
    OnOpen,
    StartingSize,
    TemplateQuality,
    TemplateSettings,
)
from descpy_api.domain.templates.names import MAX_NAME_LENGTH, clean_name, name_key, refuse_reserved
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args
from descpy_api.infrastructure.scrcpy.phone_sound import sound_only

SERIAL = "1A2B3C4D"
CHROME = DeviceApp("Chrome", "com.android.chrome", AppKind.SYSTEM)
EVERY_CHOICE_CHANGED = TemplateSettings(
    starting_size=StartingSize.FHD,
    on_close=OnClose.MOVE,
    on_open=OnOpen.RESTART,
    keyboard=Keyboard.WINDOW,
    audio=False,
    quality=TemplateQuality.LOW,
)


def args(settings: TemplateSettings) -> set[str]:
    return set(build_scrcpy_args(app_options(settings, SERIAL, CHROME)))


DEFAULT_ARGS = {
    f"--serial={SERIAL}",
    "--new-display=412x915/160",
    "--flex-display",
    "--render-fit=letterbox",
    "--no-vd-system-decorations",
    "--display-ime-policy=fallback",
    "--keep-active",
    "--video-bit-rate=16M",
    "--start-app=com.android.chrome",
    "--window-title=Chrome",
}


# Choices


def test_default_is_the_first_choice_of_everything():
    assert DEFAULT_TEMPLATE.id == 0
    assert DEFAULT_TEMPLATE.name == "Default"
    assert DEFAULT_TEMPLATE.is_built_in
    assert DEFAULT_TEMPLATE.settings == TemplateSettings(
        starting_size=StartingSize.PHONE,
        on_close=OnClose.CLOSE,
        on_open=OnOpen.RESUME,
        keyboard=Keyboard.PHONE,
        audio=True,
        quality=TemplateQuality.BEST,
    )
    assert args(DEFAULT_TEMPLATE.settings) == DEFAULT_ARGS


@pytest.mark.parametrize(
    ("change", "removed", "added"),
    [
        ({"starting_size": "tablet"}, "--new-display=412x915/160", {"--new-display=1280x800/160"}),
        ({"starting_size": "1080p"}, "--new-display=412x915/160", {"--new-display=1920x1080/160"}),
        ({"starting_size": "1440p"}, "--new-display=412x915/160", {"--new-display=2560x1440/160"}),
        ({"on_close": "move"}, None, {"--no-vd-destroy-content"}),
        (
            {"on_open": "restart"},
            "--start-app=com.android.chrome",
            {"--start-app=+com.android.chrome"},
        ),
        ({"keyboard": "window"}, "--display-ime-policy=fallback", {"--display-ime-policy=local"}),
        ({"audio": False}, None, {"--no-audio"}),
        (
            {"quality": "balanced"},
            "--video-bit-rate=16M",
            {"--video-bit-rate=8M", "--max-fps=60.0"},
        ),
        ({"quality": "low"}, "--video-bit-rate=16M", {"--video-bit-rate=2M", "--max-fps=30.0"}),
    ],
    ids=lambda value: "-".join(map(str, value.values())) if isinstance(value, dict) else "",
)
def test_each_choice_changes_only_its_own_arguments(change, removed, added):
    stored = {
        "starting_size": "phone",
        "on_close": "close",
        "on_open": "resume",
        "keyboard": "phone",
        "audio": True,
        "quality": "best",
    }
    settings = TemplateSettings.from_stored(**(stored | change))
    assert args(settings) == DEFAULT_ARGS - {removed} | added


def test_every_choice_can_be_changed_at_once():
    assert args(EVERY_CHOICE_CHANGED) == {
        f"--serial={SERIAL}",
        "--new-display=1920x1080/160",
        "--flex-display",
        "--render-fit=letterbox",
        "--no-vd-system-decorations",
        "--no-vd-destroy-content",
        "--display-ime-policy=local",
        "--keep-active",
        "--video-bit-rate=2M",
        "--max-fps=30.0",
        "--start-app=+com.android.chrome",
        "--window-title=Chrome",
        "--no-audio",
    }


@pytest.mark.parametrize("quality", TemplateQuality)
@pytest.mark.parametrize("size", StartingSize)
def test_no_quality_sets_a_size(quality, size):
    options = app_options(TemplateSettings(starting_size=size, quality=quality), SERIAL, CHROME)
    assert options.max_size is None
    assert (
        options.new_display
        == app_options(TemplateSettings(starting_size=size), SERIAL, CHROME).new_display
    )


def test_the_hidden_scrcpy_for_the_sound_gets_nothing_from_the_window():
    options = app_options(replace(EVERY_CHOICE_CHANGED, audio=True), SERIAL, CHROME)
    assert set(build_scrcpy_args(sound_only(options))) == {
        f"--serial={SERIAL}",
        "--no-video",
        "--no-window",
        "--no-control",
        "--require-audio",
    }


@pytest.mark.parametrize("field", ["starting_size", "on_close", "on_open", "keyboard", "quality"])
@pytest.mark.parametrize("value", ["legacy", "", None, 1])
def test_an_unknown_stored_choice_falls_back_alone(field, value):
    stored = {
        "starting_size": "1080p",
        "on_close": "move",
        "on_open": "restart",
        "keyboard": "window",
        "audio": False,
        "quality": "low",
    }
    assert TemplateSettings.from_stored(**stored) == EVERY_CHOICE_CHANGED
    expected = replace(EVERY_CHOICE_CHANGED, **{field: getattr(TemplateSettings(), field)})
    assert TemplateSettings.from_stored(**(stored | {field: value})) == expected


def test_a_stored_audio_that_is_no_boolean_falls_back():
    settings = TemplateSettings.from_stored(
        starting_size="phone",
        on_close="close",
        on_open="resume",
        keyboard="phone",
        audio="yes",
        quality="best",
    )
    assert settings.audio is True


def test_settings_cannot_change():
    with pytest.raises((AttributeError, ValidationError)):
        DEFAULT_TEMPLATE.settings.audio = False  # type: ignore[misc]


# Names


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("Work chat", "Work chat"),
        ("  Work chat\t", "Work chat"),
        ("x", "x"),
        ("a" * MAX_NAME_LENGTH, "a" * MAX_NAME_LENGTH),
        # Counted as code points, not as UTF-16 units or bytes.
        ("🎵" * MAX_NAME_LENGTH, "🎵" * MAX_NAME_LENGTH),
        (f" {'a' * MAX_NAME_LENGTH} ", "a" * MAX_NAME_LENGTH),
        ("Trình duyệt 音楽 👨‍👩‍👧", "Trình duyệt 音楽 👨‍👩‍👧"),
        ("--record=x.mp4", "--record=x.mp4"),
    ],
)
def test_a_name_is_kept_without_the_spaces_around_it(raw, name):
    assert clean_name(raw) == name


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "a" * (MAX_NAME_LENGTH + 1),
        "a\nb",
        "a\x00b",
        "a\x7fb",
        "a\u0085b",
        "a\u2028b",
        "a\ud800b",
    ],
)
def test_a_name_that_cannot_be_shown_is_refused(raw):
    with pytest.raises(ValueError, match="name"):
        clean_name(raw)


@pytest.mark.parametrize(
    ("first", "second"),
    [("Work chat", "wORK CHAT"), ("Nhạc", "Nha\u0323c"), ("ÉTÉ", "e\u0301te\u0301")],
)
def test_names_that_look_the_same_have_one_key(first, second):
    assert name_key(first) == name_key(second)


def test_different_names_have_different_keys():
    assert name_key("Work chat") != name_key("Work chats")


def test_the_name_of_the_built_in_template_is_reserved():
    for name in ("default", "DEFAULT"):
        with pytest.raises(TemplateNameTakenError):
            refuse_reserved(name)
    refuse_reserved("Default 2")
