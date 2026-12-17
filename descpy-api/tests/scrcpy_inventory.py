"""Upstream scrcpy 5.0 option inventory, deliberately independent of runtime field metadata."""

import json
from pathlib import Path

INVENTORY = json.loads(
    (Path(__file__).parent / "fixtures" / "scrcpy-5.0-options.json").read_text(encoding="utf-8")
)
OPTIONS = INVENTORY["options"]

_FIELD_OVERRIDES = {
    "--help": "show_help",
    "-G": "gamepad_hid",
    "-K": "keyboard_hid",
    "-M": "mouse_hid",
}


def field_name(option: str) -> str:
    return _FIELD_OVERRIDES.get(option) or option.removeprefix("--").replace("-", "_")


SWITCH_FIELDS = sorted(field_name(item["option"]) for item in OPTIONS if item["mode"] == "switch")

# A valid value for every option that is not a switch.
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


def sample_value(item: dict) -> object:
    """A valid value for an inventory option: True for switches, VALUES otherwise."""
    return True if item["mode"] == "switch" else VALUES[field_name(item["option"])]


def expected_arg(item: dict, value: object) -> str:
    return item["option"] if item["mode"] == "switch" else f"{item['option']}={value}"
