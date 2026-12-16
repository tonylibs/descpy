import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from descpy_api.tools import scrcpy_command
from descpy_api.tools.scrcpy_command import (
    build_scrcpy_args,
    build_scrcpy_command,
    format_scrcpy_command,
)
from descpy_api.tools.scrcpy_settings import SCRCPY_SETTINGS_VERSION, CliOption, ScrcpySettings

INVENTORY = json.loads(
    (Path(__file__).parent / "fixtures" / "scrcpy-5.0-options.json").read_text(encoding="utf-8")
)
SHORT_FIELDS = {"-G": "gamepad_hid", "-K": "keyboard_hid", "-M": "mouse_hid"}
# Deliberately independent of runtime field metadata and validators.
VALUES = {
    "angle": 22.5,
    "audio_bit_rate": "128K",
    "audio_buffer": 50,
    "audio_codec": "opus",
    "audio_codec_options": "bitrate-mode=2",
    "audio_encoder": "c2.android.opus.encoder",
    "audio_source": "mic",
    "audio_output_buffer": 10,
    "background_color": "#f80",
    "camera_ar": "4:3",
    "camera_facing": "front",
    "camera_fps": 120,
    "camera_id": "0",
    "camera_size": "1920x1080",
    "camera_zoom": 1.5,
    "capture_orientation": "@flip90",
    "crop": "800:600:20:30",
    "display_id": 0,
    "display_ime_policy": "local",
    "display_orientation": "flip90",
    "gamepad": "uhid",
    "hwdec": "d3d11va",
    "keyboard": "sdk",
    "max_fps": 59.94,
    "max_size": 1024,
    "min_size_alignment": 8,
    "mouse": "sdk",
    "mouse_bind": "bhsn:++++",
    "new_display": "1920x1080/420",
    "orientation": "180",
    "port": "27183:27199",
    "pause_on_exit": "if-error",
    "push_target": "/sdcard/My files/",
    "record": "My recordings/video.mkv",
    "record_format": "mkv",
    "record_orientation": "90",
    "render_driver": "opengl",
    "render_fit": "letterbox",
    "screen_off_timeout": 60,
    "serial": "device-123",
    "shortcut_mod": "lctrl,rsuper",
    "start_app": "+?firefox",
    "tcpip": "+192.168.1.2:5555",
    "time_limit": 30,
    "tunnel_host": "127.0.0.1",
    "tunnel_port": 0,
    "v4l2_sink": "/dev/video2",
    "v4l2_buffer": 0,
    "verbosity": "debug",
    "video_bit_rate": "8M",
    "video_buffer": 0,
    "video_codec": "h265",
    "video_codec_options": "profile=1",
    "video_encoder": "c2.android.avc.encoder",
    "video_source": "display",
    "window_title": "My phone",
    "window_x": -120,
    "window_y": "auto",
    "window_width": 0,
    "window_height": 600,
}


def field_name(option):
    return SHORT_FIELDS[option] if option in SHORT_FIELDS else option[2:].replace("-", "_")


def test_inventory_matches_every_field_and_argument_mode():
    assert INVENTORY["version"] == SCRCPY_SETTINGS_VERSION == "5.0"
    assert len(INVENTORY["options"]) == 112
    expected = {
        field_name(item["option"]): (item["option"], item["mode"]) for item in INVENTORY["options"]
    }
    actual = {}
    for name, field in ScrcpySettings.model_fields.items():
        [option] = [item for item in field.metadata if isinstance(item, CliOption)]
        actual[name] = option.flag, option.mode
    assert actual == expected
    assert set(VALUES) == {
        field_name(item["option"]) for item in INVENTORY["options"] if item["mode"] != "switch"
    }


@pytest.mark.parametrize("item", INVENTORY["options"], ids=lambda item: item["option"])
def test_every_option_serializes_and_rejects_invalid_types(item):
    name = field_name(item["option"])
    value = True if item["mode"] == "switch" else VALUES[name]
    expected = item["option"] if item["mode"] == "switch" else f"{item['option']}={value}"
    settings = ScrcpySettings(**{name: value})
    assert build_scrcpy_args(settings) == [expected]
    assert build_scrcpy_args(ScrcpySettings.model_validate_json(settings.model_dump_json())) == [
        expected
    ]
    with pytest.raises(ValidationError):
        ScrcpySettings(**{name: object()})
    with pytest.raises(ValidationError):
        ScrcpySettings(**{name: "bad\x00value"})
    if item["mode"] == "switch":
        assert build_scrcpy_args(ScrcpySettings(**{name: False})) == []
        for bad in (1, 0, "true", None):
            with pytest.raises(ValidationError):
                ScrcpySettings(**{name: bad})


def test_defaults_and_stable_order():
    assert build_scrcpy_args(ScrcpySettings()) == []
    values = {
        field_name(item["option"]): True
        for item in INVENTORY["options"]
        if item["mode"] == "switch"
    } | VALUES
    settings = ScrcpySettings(**values)
    expected = []
    inventory = {field_name(item["option"]): item for item in INVENTORY["options"]}
    for name in sorted(values):
        item = inventory[name]
        expected.append(
            item["option"] if item["mode"] == "switch" else f"{item['option']}={values[name]}"
        )
    assert build_scrcpy_args(settings) == expected
    assert build_scrcpy_args(ScrcpySettings(**dict(reversed(list(values.items()))))) == expected


@pytest.mark.parametrize("field", ["tcpip", "new_display"])
@pytest.mark.parametrize("value,emitted", [(None, False), (False, False), (True, True)])
def test_optional_bare_flags(field, value, emitted):
    assert build_scrcpy_args(ScrcpySettings(**{field: value})) == (
        ["--" + field.replace("_", "-")] if emitted else []
    )


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, []),
        (True, ["--pause-on-exit=true"]),
        (False, ["--pause-on-exit=false"]),
        ("if-error", ["--pause-on-exit=if-error"]),
    ],
)
def test_pause_on_exit(value, expected):
    assert build_scrcpy_args(ScrcpySettings(pause_on_exit=value)) == expected


@pytest.mark.parametrize(
    "field,value",
    [
        ("audio_bit_rate", 0),
        ("video_bit_rate", 2**31 - 1),
        ("video_bit_rate", "8m"),
        ("video_bit_rate", "128k"),
        ("video_bit_rate", "0"),
        ("video_bit_rate", "0M"),
        ("max_size", 65535),
        ("max_size", 0),
        ("window_x", -32767),
        ("window_y", 32767),
        ("window_height", 65535),
        ("window_width", 0),
        ("display_id", 2**31 - 1),
        ("camera_fps", 65535),
        ("audio_buffer", 3_600_000),
        ("audio_output_buffer", 1000),
        ("video_buffer", 0),
        ("v4l2_buffer", 3_600_000),
        ("time_limit", 2**31 - 1),
        ("screen_off_timeout", (2**31 - 1) // 1000),
        ("tunnel_port", 65535),
        ("min_size_alignment", 1),
        ("min_size_alignment", 16),
        ("port", 0),
        ("port", "0:65535"),
        ("port", "65535:0"),
        ("camera_ar", "sensor"),
        ("camera_ar", "1.6"),
        ("camera_ar", "16:9"),
        ("new_display", "/240"),
        ("new_display", "1920x1080"),
        ("tcpip", "phone.local:5555"),
        ("tcpip", "192.168.1.2"),
        ("tcpip", "[::1]:5555"),
        ("tcpip", "+[::1]"),
        ("camera_size", "1x1"),
        ("crop", "1:1:0:0"),
        ("capture_orientation", "@"),
        ("capture_orientation", "flip270"),
        ("capture_orientation", "@0"),
        ("display_orientation", "flip180"),
        ("orientation", "flip0"),
        ("mouse_bind", "----"),
        ("shortcut_mod", "lctrl,rctrl,lalt,ralt,lsuper,rsuper"),
        ("background_color", "ABCDEF"),
        ("background_color", "#abc"),
        ("audio_codec_options", ""),
        ("video_codec_options", "profile=-1"),
        ("video_codec_options", r"name:string=a\,b,path:string=C:\\Video,rate:float=1.5"),
        ("video_codec_options", "name:string=,size:long=9223372036854775807"),
        ("video_codec_options", "key:string=a=b"),
        ("video_codec_options", "profile=1,"),
        ("window_title", ""),
        ("window_title", "  Keep spaces  "),
        ("render_driver", "custom-driver"),
        ("video_encoder", "vendor.dynamic.encoder"),
        ("record", r"C:\missing folder\new recording.mkv"),
        ("max_fps", 0),
        ("max_fps", 60),
        ("angle", -45),
        ("camera_zoom", 0),
    ],
)
def test_valid_values(field, value):
    args = build_scrcpy_args(ScrcpySettings(**{field: value}))
    emitted = float(value) if field in {"max_fps", "angle", "camera_zoom"} else value
    assert args == [f"--{field.replace('_', '-')}={emitted}"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_size", -1),
        ("max_size", 65536),
        ("max_size", "1024"),
        ("max_size", True),
        ("video_bit_rate", -1),
        ("video_bit_rate", 2**31),
        ("video_bit_rate", "2148M"),
        ("video_bit_rate", True),
        ("video_bit_rate", "1.5M"),
        ("video_bit_rate", "8MB"),
        ("window_x", -32768),
        ("window_y", 32768),
        ("window_height", 65536),
        ("audio_buffer", 3_600_001),
        ("audio_output_buffer", 1001),
        ("display_id", 2**31),
        ("camera_fps", 65536),
        ("time_limit", 2**31),
        ("screen_off_timeout", (2**31 - 1) // 1000 + 1),
        ("tunnel_port", 65536),
        ("min_size_alignment", 3),
        ("min_size_alignment", True),
        ("min_size_alignment", 32),
        ("port", True),
        ("port", "65536"),
        ("port", "-1:2"),
        ("port", "1:2:3"),
        ("camera_ar", "0"),
        ("camera_ar", "4:0"),
        ("camera_ar", "NaN"),
        ("camera_ar", "1_6"),
        ("camera_ar", "1:2:3"),
        ("new_display", ""),
        ("new_display", "0x100"),
        ("new_display", "/0"),
        ("new_display", "100x100/"),
        ("new_display", "1x1/2/3"),
        ("camera_size", "0x100"),
        ("camera_size", "1x2147483648"),
        ("crop", "1:2:3"),
        ("crop", "1:2:-3:4"),
        ("crop", "0:1:0:0"),
        ("tcpip", ""),
        ("tcpip", "+"),
        ("tcpip", "bad host"),
        ("tcpip", "host:65536"),
        ("tcpip", "999.2.3.4"),
        ("tcpip", "[bad]:5555"),
        ("tunnel_host", "localhost"),
        ("tunnel_host", "256.0.0.1"),
        ("capture_orientation", ""),
        ("capture_orientation", "@45"),
        ("display_orientation", 90),
        ("record_orientation", "flip0"),
        ("mouse_bind", "+++"),
        ("mouse_bind", "abcd"),
        ("shortcut_mod", "lctrl+ralt"),
        ("shortcut_mod", "lctrl,"),
        ("background_color", "#abcd"),
        ("audio_codec_options", "key"),
        ("audio_codec_options", "=1"),
        ("audio_codec_options", "key:bool=true"),
        ("audio_codec_options", "key:int=1.5"),
        ("audio_codec_options", "key=2147483648"),
        ("audio_codec_options", "key:long=9223372036854775808"),
        ("audio_codec_options", "key:float=nan"),
        ("audio_codec_options", "key:float=1_6"),
        ("audio_codec_options", "key:float=1e50"),
        ("video_codec", "jpeg"),
        ("audio_codec", "mp3"),
        ("video_source", "file"),
        ("audio_source", "speaker"),
        ("camera_facing", "any"),
        ("keyboard", "usb"),
        ("mouse", "usb"),
        ("gamepad", "sdk"),
        ("record_format", "avi"),
        ("render_fit", "fill"),
        ("verbosity", "warning"),
        ("display_ime_policy", "auto"),
        ("hwdec", "cuda"),
        ("pause_on_exit", "false"),
        ("pause_on_exit", 0),
        ("max_fps", float("nan")),
        ("max_fps", float("inf")),
        ("max_fps", -1),
        ("max_fps", True),
        ("camera_zoom", -1),
        ("angle", 1e100),
        ("angle", "90"),
    ],
)
def test_invalid_values(field, value):
    with pytest.raises(ValidationError):
        ScrcpySettings(**{field: value})


def test_unknown_fields_and_immutability():
    for unknown in ("extra_args", "--max-size", "max-size", "m"):
        with pytest.raises(ValidationError):
            ScrcpySettings(**{unknown: "1024"})
    with pytest.raises(ValidationError):
        ScrcpySettings().max_size = -1


def test_combinations_and_platform_support_are_left_to_scrcpy():
    # Individually valid options remain expressible on any host.
    settings = ScrcpySettings(
        no_audio=True,
        require_audio=True,
        select_usb=True,
        select_tcpip=True,
        camera_size="1280x720",
        video_source="display",
        v4l2_sink="/dev/video2",
        hwdec="vaapi",
    )
    assert "--no-audio" in build_scrcpy_args(settings)
    assert "--require-audio" in build_scrcpy_args(settings)


def test_building_is_pure(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("building a command must not discover binaries or perform I/O")

    for name in ("resolve", "exists", "is_file", "stat", "open"):
        monkeypatch.setattr(Path, name, forbidden)
    monkeypatch.setattr(shutil, "which", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    command = build_scrcpy_command(Path("not-installed/scrcpy"), ScrcpySettings(record="new.mkv"))
    assert command == [str(Path("not-installed/scrcpy")), "--record=new.mkv"]
    assert format_scrcpy_command(command)


TEXT_VALUES = [
    "",
    "phone screen",
    'phone "quoted"',
    "phone's screen",
    "Điện thoại 📱",
    r"C:\a b\\",
    r"a\\\"b",
    "& echo nope | $HOME $(whoami); %PATH% ! ^ < >",
    "--record=unexpected.mkv",
    "line one\nline two",
]


@pytest.mark.parametrize("text", TEXT_VALUES)
def test_text_argument_is_preserved(text):
    assert build_scrcpy_args(ScrcpySettings(window_title=text)) == [f"--window-title={text}"]


def test_posix_format_round_trip():
    args = ["scrcpy", *TEXT_VALUES]
    assert shlex.split(format_scrcpy_command(args, platform="posix")) == args
    assert format_scrcpy_command(["scrcpy", "--window-title=My phone"], platform="posix") == (
        "scrcpy '--window-title=My phone'"
    )


def test_windows_format_examples():
    assert (
        format_scrcpy_command(
            [r"C:\Program Files\scrcpy.exe", "--window-title=My phone", 'a"b', "C:\\a b\\"],
            platform="windows",
        )
        == '"C:\\Program Files\\scrcpy.exe" "--window-title=My phone" a\\"b "C:\\a b\\\\"'
    )


@pytest.mark.parametrize("host,platform", [("win32", "windows"), ("linux", "posix")])
def test_formatter_defaults_to_host(monkeypatch, host, platform):
    monkeypatch.setattr(scrcpy_command, "sys", SimpleNamespace(platform=host))
    args = ["scrcpy", "--window-title=My phone"]
    assert format_scrcpy_command(args) == format_scrcpy_command(args, platform=platform)


def test_command_input_validation():
    with pytest.raises(ValueError):
        build_scrcpy_command(Path("bad\x00path"), ScrcpySettings())
    with pytest.raises(ValueError):
        format_scrcpy_command(["bad\x00arg"])
    with pytest.raises(ValueError):
        format_scrcpy_command(["scrcpy"], platform="cmd")
    with pytest.raises(TypeError):
        format_scrcpy_command("scrcpy --no-audio")


def test_real_process_receives_generated_arguments(tmp_path):
    recorder = tmp_path / "record arguments.py"
    recorder.write_text(
        "import json, sys\nprint(json.dumps(sys.argv[1:], ensure_ascii=True))\n", encoding="utf-8"
    )
    args = build_scrcpy_args(
        ScrcpySettings(
            window_title=" ".join(TEXT_VALUES),
            record=r"C:\recordings\phone's video.mkv",
            new_display=True,
            pause_on_exit=False,
        )
    )
    command = [*build_scrcpy_command(Path(sys.executable), ScrcpySettings()), str(recorder), *args]
    result = subprocess.run(
        command,
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=5,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    assert json.loads(result.stdout) == args
    if sys.platform == "win32":
        # Let the Windows process parser independently verify the preview quotes.
        result = subprocess.run(
            format_scrcpy_command(command, platform="windows"),
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        assert json.loads(result.stdout) == args


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
def test_real_scrcpy_5_help_matches_inventory():
    command = build_scrcpy_command(Path(shutil.which("scrcpy")), ScrcpySettings(help=True))
    result = subprocess.run(
        command,
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=5,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    output = result.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    if not output.startswith("scrcpy 5.0 "):
        pytest.skip("option inventory is pinned to scrcpy 5.0")
    section = output.split("Options:\n", 1)[1].split("Shortcuts:\n", 1)[0]
    actual = {}
    for line in section.splitlines():
        if not re.match(r"^    -", line):
            continue
        option = re.search(r"--[\w-]+", line) or re.search(r"-[GKM]", line)
        assert option
        suffix = line[option.end() :]
        actual[option[0]] = (
            "optional"
            if suffix.startswith("[=")
            else ("value" if suffix.startswith("=") else "switch")
        )
    assert actual == {item["option"]: item["mode"] for item in INVENTORY["options"]}


def test_build_mirror_arguments():
    settings = ScrcpySettings(max_size=1024, no_audio=True, window_title="My phone")
    assert build_scrcpy_args(settings) == [
        "--max-size=1024",
        "--no-audio",
        "--window-title=My phone",
    ]
