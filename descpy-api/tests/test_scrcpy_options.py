import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError
from pydantic.fields import FieldInfo
from scrcpy_inventory import INVENTORY, OPTIONS, SWITCH_FIELDS, VALUES, field_name, sample_value

from descpy_api.domain.scrcpy.options import (
    CLI_OPTIONS,
    SCRCPY_CLI_VERSION,
    ScrcpyOptions,
    _cli_option,
)

ALL_FIELDS = sorted(field_name(item["option"]) for item in OPTIONS)
# optional_bool is a descpy distinction; upstream calls it an optional argument.
UPSTREAM_MODES = {"optional_bool": "optional"}


def test_inventory_is_pinned_to_cli_version():
    assert INVENTORY["version"] == SCRCPY_CLI_VERSION == "5.0"
    assert len(OPTIONS) == 112


def test_docker_image_bundles_the_cli_version():
    # CI compares the inventory with the binary pinned here, so the two must move together.
    dockerfile = (Path(__file__).parents[1] / "Dockerfile").read_text(encoding="utf-8")
    pins = re.findall(r"/download/v([^/\s]+)/scrcpy-linux-x86_64-v(\S+)\.tar\.gz", dockerfile)
    assert pins == [(SCRCPY_CLI_VERSION, SCRCPY_CLI_VERSION)]


def test_windows_scrcpy_pin_matches_cli_version():
    pin_path = Path(__file__).parents[1] / "packaging" / "scrcpy-win64.json"
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    assert pin["version"] == SCRCPY_CLI_VERSION
    expected_suffix = f"/download/v{SCRCPY_CLI_VERSION}/scrcpy-win64-v{SCRCPY_CLI_VERSION}.zip"
    assert pin["url"].startswith("https://github.com/Genymobile/scrcpy/releases")
    assert pin["url"].endswith(expected_suffix)
    assert re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])


def test_cli_options_match_inventory():
    expected = {field_name(item["option"]): (item["option"], item["mode"]) for item in OPTIONS}
    actual = {
        name: (option.flag, UPSTREAM_MODES.get(option.mode, option.mode))
        for name, option in CLI_OPTIONS.items()
    }
    assert actual == expected


def test_cli_options_are_ordered_by_field_name():
    assert list(CLI_OPTIONS) == sorted(ScrcpyOptions.model_fields)


def test_sample_values_cover_every_value_option():
    assert set(VALUES) == set(ALL_FIELDS) - set(SWITCH_FIELDS)


def test_field_without_cli_option_is_rejected():
    with pytest.raises(TypeError, match="needs exactly one CliOption"):
        _cli_option("plain", FieldInfo(annotation=int))


@pytest.mark.parametrize("item", OPTIONS, ids=lambda item: item["option"])
def test_every_option_accepts_a_valid_value(item):
    name = field_name(item["option"])
    value = sample_value(item)
    assert getattr(ScrcpyOptions(**{name: value}), name) == value


@pytest.mark.parametrize("item", OPTIONS, ids=lambda item: item["option"])
def test_every_option_survives_json_round_trip(item):
    options = ScrcpyOptions(**{field_name(item["option"]): sample_value(item)})
    assert ScrcpyOptions.model_validate_json(options.model_dump_json()) == options


@pytest.mark.parametrize("name", ALL_FIELDS)
def test_every_option_rejects_wrong_types(name):
    with pytest.raises(ValidationError):
        ScrcpyOptions(**{name: object()})


@pytest.mark.parametrize("name", ALL_FIELDS)
def test_every_option_rejects_nul(name):
    with pytest.raises(ValidationError, match="NUL"):
        ScrcpyOptions(**{name: "bad\x00value"})


@pytest.mark.parametrize("value", [1, 0, "true", None])
@pytest.mark.parametrize("name", SWITCH_FIELDS)
def test_switches_accept_only_booleans(name, value):
    with pytest.raises(ValidationError):
        ScrcpyOptions(**{name: value})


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
        ("video_codec_options", "name:string=a,profile=1,rate:float=1.5"),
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
def test_valid_values_are_kept_exactly(field, value):
    assert getattr(ScrcpyOptions(**{field: value}), field) == value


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
        # scrcpy reads a leading zero as octal: 08M is an error and 010M means 8M.
        ("video_bit_rate", "08M"),
        ("video_bit_rate", "010M"),
        ("audio_bit_rate", "00"),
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
        ("min_size_alignment", 1.0),
        ("min_size_alignment", 32),
        ("port", True),
        ("port", "65536"),
        ("port", "-1:2"),
        ("port", "1:2:3"),
        ("port", "010"),
        ("port", "08:09"),
        ("port", "8:09"),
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
        ("camera_size", "1920*1080"),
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
        ("audio_codec_options", "a=1,,b=2"),
        ("audio_codec_options", ","),
        ("audio_codec_options", "a=1,,"),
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
        ("record", ""),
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
        ScrcpyOptions(**{field: value})


# The characters that validate_string() rejects in scrcpy's app/src/server.c.
@pytest.mark.parametrize("char", " ;'\"*$?&`#\\|<>[]{}()!~\r\n")
@pytest.mark.parametrize(
    "field",
    ["audio_codec_options", "audio_encoder", "camera_id", "video_codec_options", "video_encoder"],
)
def test_server_params_reject_shell_characters(field, char):
    with pytest.raises(ValidationError, match="shell characters"):
        ScrcpyOptions(**{field: f"key:string=a{char}b"})


@pytest.mark.parametrize("unknown", ["extra_args", "--max-size", "max-size", "m", "help"])
def test_unknown_fields_are_rejected(unknown):
    with pytest.raises(ValidationError):
        ScrcpyOptions(**{unknown: "1024"})


def test_options_are_immutable():
    with pytest.raises(ValidationError):
        ScrcpyOptions().max_size = -1


def test_combinations_and_platform_support_are_left_to_scrcpy():
    # Individually valid options remain expressible together on any host.
    ScrcpyOptions(
        no_audio=True,
        require_audio=True,
        select_usb=True,
        select_tcpip=True,
        camera_size="1280x720",
        video_source="display",
        v4l2_sink="/dev/video2",
        hwdec="vaapi",
    )
