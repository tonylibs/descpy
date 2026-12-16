"""Typed options for the pinned scrcpy 5.0 CLI, independent of HTTP and the OS.

Bounds follow app/src/cli.c; compound syntax follows the Android server parsers.
Defaults mean "do not pass this option", leaving scrcpy in charge of its defaults.
"""

import math
import re
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

SCRCPY_SETTINGS_VERSION = "5.0"
_INT_MAX = 2**31 - 1
_FLOAT_MAX = 3.4028234663852886e38


@dataclass(frozen=True)
class CliOption:
    """Explicit mapping from a model field to one supported CLI option."""

    flag: str
    mode: Literal["switch", "value", "optional"] = "value"
    boolean_value: bool = False


def _bit_rate(value: int | str) -> int | str:
    if isinstance(value, str):
        match = re.fullmatch(r"([0-9]+)([KMkm]?)", value)
        if match is None:
            raise ValueError("expected bits/s or an integer with a K or M suffix")
        number, suffix = match.groups()
        numeric = int(number) * {"": 1, "k": 1000, "m": 1_000_000}[suffix.lower()]
    else:
        numeric = value
    if not 0 <= numeric <= _INT_MAX:
        raise ValueError("bitrate must be between 0 and 2147483647 bits/s")
    return value


def _size(value: str) -> str:
    if not re.fullmatch(r"[0-9]+x[0-9]+", value):
        raise ValueError("expected widthxheight")
    if not all(0 < int(part) <= _INT_MAX for part in value.split("x")):
        raise ValueError("dimensions must be positive 32-bit integers")
    return value


def _crop(value: str) -> str:
    if not re.fullmatch(r"[0-9]+:[0-9]+:[0-9]+:[0-9]+", value):
        raise ValueError("expected width:height:x:y")
    width, height, x, y = map(int, value.split(":"))
    if not (0 < width <= _INT_MAX and 0 < height <= _INT_MAX):
        raise ValueError("crop dimensions must be positive 32-bit integers")
    if not (0 <= x <= _INT_MAX and 0 <= y <= _INT_MAX):
        raise ValueError("crop offsets must be nonnegative 32-bit integers")
    return value


def _new_display(value: str) -> str:
    size, separator, dpi = value.partition("/")
    if size:
        _size(size)
    if separator:
        if not re.fullmatch(r"[0-9]+", dpi) or not 0 < int(dpi) <= _INT_MAX:
            raise ValueError("display DPI must be a positive 32-bit integer")
    elif not size:
        raise ValueError("use True for a new display with default dimensions")
    return value


def _port_range(value: str) -> str:
    if not re.fullmatch(r"[0-9]+(?::[0-9]+)?", value):
        raise ValueError("expected port or port:port")
    if not all(0 <= int(part) <= 65535 for part in value.split(":")):
        raise ValueError("ports must be between 0 and 65535")
    # scrcpy accepts both ascending and descending ranges.
    return value


def _tcpip(value: str) -> str:
    address = value.removeprefix("+")
    if address.startswith("["):
        match = re.fullmatch(r"\[([^]]+)\](?::([0-9]+))?", address)
        if match is None:
            raise ValueError("expected [IPv6] or [IPv6]:port")
        IPv6Address(match[1])
        port = match[2]
    else:
        match = re.fullmatch(r"([^\s:/+\[\]]+)(?::([0-9]+))?", address)
        if match is None:
            raise ValueError("expected a host or host:port, optionally prefixed by +")
        host, port = match.groups()
        if re.fullmatch(r"[0-9.]+", host):
            IPv4Address(host)
    if port is not None and not 0 <= int(port) <= 65535:
        raise ValueError("TCP/IP port must be between 0 and 65535")
    return value


def _ipv4(value: str) -> str:
    IPv4Address(value)
    return value


def _float_string(value: str) -> float:
    # Python's float() accepts underscores and Unicode digits that the Android
    # parser does not. Validate decimal CLI syntax before converting it.
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value):
        raise ValueError("expected a decimal float")
    number = float(value)
    if not math.isfinite(number) or abs(number) > _FLOAT_MAX:
        raise ValueError("float must be finite and in range")
    return number


def _camera_ar(value: str) -> str:
    if value == "sensor":
        return value
    if ":" in value:
        if not re.fullmatch(r"[0-9]+:[0-9]+", value):
            raise ValueError("expected sensor, width:height, or a positive ratio")
        if not all(0 < int(part) <= _INT_MAX for part in value.split(":")):
            raise ValueError("aspect ratio components must be positive 32-bit integers")
    else:
        ratio = _float_string(value)
        if ratio <= 0:
            raise ValueError("aspect ratio must be a positive finite float")
    return value


def _codec_options(value: str) -> str:
    # Commas and backslashes can be escaped in codec values. Preserve the input;
    # unescape only for validation, following CodecOption.java's tokenizer.
    items: list[str] = []
    current: list[str] = []
    escape = False
    for char in value:
        if char == "\\":
            if escape:
                current.append(char)
            escape = not escape
        elif char == ",":
            if escape:
                current.append(char)
                escape = False
            else:
                items.append("".join(current))
                current.clear()
        else:
            current.append(char)
    if current:
        items.append("".join(current))
    for item in items:
        key_type, separator, raw = item.partition("=")
        key, colon, kind = key_type.partition(":")
        if not separator or not key:
            raise ValueError("codec options require key[:type]=value")
        kind = kind if colon else "int"
        if kind in {"int", "long"}:
            if not re.fullmatch(r"[+-]?[0-9]+", raw):
                raise ValueError("codec integer value is invalid")
            bits = 32 if kind == "int" else 64
            if not -(2 ** (bits - 1)) <= int(raw) < 2 ** (bits - 1):
                raise ValueError(f"codec {kind} value is out of range")
        elif kind == "float":
            _float_string(raw)
        elif kind != "string":
            raise ValueError("codec type must be int, long, float, or string")
    return value


def _alignment(value: int) -> int:
    if value not in {1, 2, 4, 8, 16}:
        raise ValueError("alignment must be 1, 2, 4, 8, or 16")
    return value


U16 = Annotated[int, Field(ge=0, le=65535)]
I31 = Annotated[int, Field(ge=0, le=_INT_MAX)]
BufferMs = Annotated[int, Field(ge=0, le=3_600_000)]
FloatValue = Annotated[float, Field(ge=-_FLOAT_MAX, le=_FLOAT_MAX, allow_inf_nan=False)]
NonnegativeFloat = Annotated[FloatValue, Field(ge=0)]
Position = Annotated[int, Field(ge=-32767, le=32767)] | Literal["auto"]
BitRate = Annotated[I31 | str, AfterValidator(_bit_rate)]
Size = Annotated[str, AfterValidator(_size)]
Crop = Annotated[str, AfterValidator(_crop)]
NewDisplay = Annotated[str, AfterValidator(_new_display)]
PortRange = Annotated[str, AfterValidator(_port_range)]
Tcpip = Annotated[str, AfterValidator(_tcpip)]
Ipv4 = Annotated[str, AfterValidator(_ipv4)]
CameraAR = Annotated[str, AfterValidator(_camera_ar)]
CodecOptions = Annotated[str, AfterValidator(_codec_options)]
Orientation = Literal["0", "90", "180", "270", "flip0", "flip90", "flip180", "flip270"]
CaptureOrientation = Annotated[str, Field(pattern=r"^(?:@|@?(?:flip)?(?:0|90|180|270))$")]
MouseBind = Annotated[str, Field(pattern=r"^[+bhsn-]{4}(?::[+bhsn-]{4})?$")]
ShortcutMod = Annotated[
    str,
    Field(
        pattern=r"^(?:lctrl|rctrl|lalt|ralt|lsuper|rsuper)(?:,(?:lctrl|rctrl|lalt|ralt|lsuper|rsuper))*$"
    ),
]
BackgroundColor = Annotated[str, Field(pattern=r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")]
InputMode = Literal["disabled", "sdk", "uhid", "aoa"]


class ScrcpySettings(BaseModel):
    """Immutable, strict settings for scrcpy 5.0; combinations are validated by scrcpy.

    This is not an HTTP allowlist. A caller executing these options must authorize
    side effects such as recordings, device settings changes, and adb operations.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    always_on_top: Annotated[bool, CliOption("--always-on-top", "switch")] = False
    angle: Annotated[FloatValue | None, CliOption("--angle")] = None
    audio_bit_rate: Annotated[BitRate | None, CliOption("--audio-bit-rate")] = None
    audio_buffer: Annotated[BufferMs | None, CliOption("--audio-buffer")] = None
    audio_codec: Annotated[
        Literal["opus", "aac", "flac", "raw"] | None, CliOption("--audio-codec")
    ] = None
    audio_codec_options: Annotated[CodecOptions | None, CliOption("--audio-codec-options")] = None
    audio_dup: Annotated[bool, CliOption("--audio-dup", "switch")] = False
    audio_encoder: Annotated[str | None, CliOption("--audio-encoder")] = None
    audio_output_buffer: Annotated[
        Annotated[int, Field(ge=0, le=1000)] | None, CliOption("--audio-output-buffer")
    ] = None
    audio_source: Annotated[
        Literal[
            "output",
            "playback",
            "mic",
            "mic-unprocessed",
            "mic-camcorder",
            "mic-voice-recognition",
            "mic-voice-communication",
            "voice-call",
            "voice-call-uplink",
            "voice-call-downlink",
            "voice-performance",
        ]
        | None,
        CliOption("--audio-source"),
    ] = None
    background_color: Annotated[BackgroundColor | None, CliOption("--background-color")] = None
    camera_ar: Annotated[CameraAR | None, CliOption("--camera-ar")] = None
    camera_facing: Annotated[
        Literal["front", "back", "external"] | None, CliOption("--camera-facing")
    ] = None
    camera_fps: Annotated[U16 | None, CliOption("--camera-fps")] = None
    camera_high_speed: Annotated[bool, CliOption("--camera-high-speed", "switch")] = False
    camera_id: Annotated[str | None, CliOption("--camera-id")] = None
    camera_size: Annotated[Size | None, CliOption("--camera-size")] = None
    camera_torch: Annotated[bool, CliOption("--camera-torch", "switch")] = False
    camera_zoom: Annotated[NonnegativeFloat | None, CliOption("--camera-zoom")] = None
    capture_orientation: Annotated[
        CaptureOrientation | None, CliOption("--capture-orientation")
    ] = None
    crop: Annotated[Crop | None, CliOption("--crop")] = None
    disable_screensaver: Annotated[bool, CliOption("--disable-screensaver", "switch")] = False
    display_id: Annotated[I31 | None, CliOption("--display-id")] = None
    display_ime_policy: Annotated[
        Literal["local", "fallback", "hide"] | None, CliOption("--display-ime-policy")
    ] = None
    display_orientation: Annotated[Orientation | None, CliOption("--display-orientation")] = None
    flex_display: Annotated[bool, CliOption("--flex-display", "switch")] = False
    force_adb_forward: Annotated[bool, CliOption("--force-adb-forward", "switch")] = False
    fullscreen: Annotated[bool, CliOption("--fullscreen", "switch")] = False
    gamepad: Annotated[Literal["disabled", "uhid", "aoa"] | None, CliOption("--gamepad")] = None
    gamepad_hid: Annotated[bool, CliOption("-G", "switch")] = False
    help: Annotated[bool, CliOption("--help", "switch")] = False
    hwdec: Annotated[
        Literal["auto", "disabled", "vaapi", "d3d11va", "videotoolbox"] | None, CliOption("--hwdec")
    ] = None
    ignore_video_encoder_constraints: Annotated[
        bool, CliOption("--ignore-video-encoder-constraints", "switch")
    ] = False
    keep_active: Annotated[bool, CliOption("--keep-active", "switch")] = False
    keyboard: Annotated[InputMode | None, CliOption("--keyboard")] = None
    keyboard_hid: Annotated[bool, CliOption("-K", "switch")] = False
    kill_adb_on_close: Annotated[bool, CliOption("--kill-adb-on-close", "switch")] = False
    legacy_paste: Annotated[bool, CliOption("--legacy-paste", "switch")] = False
    list_apps: Annotated[bool, CliOption("--list-apps", "switch")] = False
    list_camera_sizes: Annotated[bool, CliOption("--list-camera-sizes", "switch")] = False
    list_cameras: Annotated[bool, CliOption("--list-cameras", "switch")] = False
    list_displays: Annotated[bool, CliOption("--list-displays", "switch")] = False
    list_encoders: Annotated[bool, CliOption("--list-encoders", "switch")] = False
    max_fps: Annotated[NonnegativeFloat | None, CliOption("--max-fps")] = None
    max_size: Annotated[U16 | None, CliOption("--max-size")] = None
    min_size_alignment: Annotated[
        Annotated[int, AfterValidator(_alignment)] | None, CliOption("--min-size-alignment")
    ] = None
    mouse: Annotated[InputMode | None, CliOption("--mouse")] = None
    mouse_bind: Annotated[MouseBind | None, CliOption("--mouse-bind")] = None
    mouse_hid: Annotated[bool, CliOption("-M", "switch")] = False
    new_display: Annotated[bool | NewDisplay | None, CliOption("--new-display", "optional")] = None
    no_audio: Annotated[bool, CliOption("--no-audio", "switch")] = False
    no_audio_playback: Annotated[bool, CliOption("--no-audio-playback", "switch")] = False
    no_cleanup: Annotated[bool, CliOption("--no-cleanup", "switch")] = False
    no_clipboard_autosync: Annotated[bool, CliOption("--no-clipboard-autosync", "switch")] = False
    no_control: Annotated[bool, CliOption("--no-control", "switch")] = False
    no_downsize_on_error: Annotated[bool, CliOption("--no-downsize-on-error", "switch")] = False
    no_key_repeat: Annotated[bool, CliOption("--no-key-repeat", "switch")] = False
    no_mipmaps: Annotated[bool, CliOption("--no-mipmaps", "switch")] = False
    no_mouse_hover: Annotated[bool, CliOption("--no-mouse-hover", "switch")] = False
    no_playback: Annotated[bool, CliOption("--no-playback", "switch")] = False
    no_power_on: Annotated[bool, CliOption("--no-power-on", "switch")] = False
    no_terminal_title: Annotated[bool, CliOption("--no-terminal-title", "switch")] = False
    no_vd_destroy_content: Annotated[bool, CliOption("--no-vd-destroy-content", "switch")] = False
    no_vd_system_decorations: Annotated[bool, CliOption("--no-vd-system-decorations", "switch")] = (
        False
    )
    no_video: Annotated[bool, CliOption("--no-video", "switch")] = False
    no_video_playback: Annotated[bool, CliOption("--no-video-playback", "switch")] = False
    no_window: Annotated[bool, CliOption("--no-window", "switch")] = False
    no_window_aspect_ratio_lock: Annotated[
        bool, CliOption("--no-window-aspect-ratio-lock", "switch")
    ] = False
    orientation: Annotated[Orientation | None, CliOption("--orientation")] = None
    otg: Annotated[bool, CliOption("--otg", "switch")] = False
    pause_on_exit: Annotated[
        bool | Literal["if-error"] | None,
        CliOption("--pause-on-exit", "optional", boolean_value=True),
    ] = None
    port: Annotated[U16 | PortRange | None, CliOption("--port")] = None
    power_off_on_close: Annotated[bool, CliOption("--power-off-on-close", "switch")] = False
    prefer_text: Annotated[bool, CliOption("--prefer-text", "switch")] = False
    print_fps: Annotated[bool, CliOption("--print-fps", "switch")] = False
    push_target: Annotated[str | None, CliOption("--push-target")] = None
    raw_key_events: Annotated[bool, CliOption("--raw-key-events", "switch")] = False
    record: Annotated[str | None, CliOption("--record")] = None
    record_format: Annotated[
        Literal["mp4", "mkv", "m4a", "mka", "opus", "aac", "flac", "wav"] | None,
        CliOption("--record-format"),
    ] = None
    record_orientation: Annotated[
        Literal["0", "90", "180", "270"] | None, CliOption("--record-orientation")
    ] = None
    render_driver: Annotated[str | None, CliOption("--render-driver")] = None
    render_fit: Annotated[
        Literal["letterbox", "stretched", "unscaled"] | None, CliOption("--render-fit")
    ] = None
    require_audio: Annotated[bool, CliOption("--require-audio", "switch")] = False
    screen_off_timeout: Annotated[
        Annotated[int, Field(ge=0, le=_INT_MAX // 1000)] | None, CliOption("--screen-off-timeout")
    ] = None
    select_tcpip: Annotated[bool, CliOption("--select-tcpip", "switch")] = False
    select_usb: Annotated[bool, CliOption("--select-usb", "switch")] = False
    serial: Annotated[str | None, CliOption("--serial")] = None
    shortcut_mod: Annotated[ShortcutMod | None, CliOption("--shortcut-mod")] = None
    show_touches: Annotated[bool, CliOption("--show-touches", "switch")] = False
    start_app: Annotated[str | None, CliOption("--start-app")] = None
    stay_awake: Annotated[bool, CliOption("--stay-awake", "switch")] = False
    tcpip: Annotated[bool | Tcpip | None, CliOption("--tcpip", "optional")] = None
    time_limit: Annotated[I31 | None, CliOption("--time-limit")] = None
    tunnel_host: Annotated[Ipv4 | None, CliOption("--tunnel-host")] = None
    tunnel_port: Annotated[U16 | None, CliOption("--tunnel-port")] = None
    turn_screen_off: Annotated[bool, CliOption("--turn-screen-off", "switch")] = False
    v4l2_buffer: Annotated[BufferMs | None, CliOption("--v4l2-buffer")] = None
    v4l2_sink: Annotated[str | None, CliOption("--v4l2-sink")] = None
    verbosity: Annotated[
        Literal["verbose", "debug", "info", "warn", "error"] | None, CliOption("--verbosity")
    ] = None
    version: Annotated[bool, CliOption("--version", "switch")] = False
    video_bit_rate: Annotated[BitRate | None, CliOption("--video-bit-rate")] = None
    video_buffer: Annotated[BufferMs | None, CliOption("--video-buffer")] = None
    video_codec: Annotated[
        Literal["h264", "h265", "av1", "vp8", "vp9"] | None, CliOption("--video-codec")
    ] = None
    video_codec_options: Annotated[CodecOptions | None, CliOption("--video-codec-options")] = None
    video_encoder: Annotated[str | None, CliOption("--video-encoder")] = None
    video_source: Annotated[Literal["display", "camera"] | None, CliOption("--video-source")] = None
    window_borderless: Annotated[bool, CliOption("--window-borderless", "switch")] = False
    window_height: Annotated[U16 | None, CliOption("--window-height")] = None
    window_title: Annotated[str | None, CliOption("--window-title")] = None
    window_width: Annotated[U16 | None, CliOption("--window-width")] = None
    window_x: Annotated[Position | None, CliOption("--window-x")] = None
    window_y: Annotated[Position | None, CliOption("--window-y")] = None

    @field_validator("*", mode="before")
    @classmethod
    def reject_nul(cls, value: Any) -> Any:
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("scrcpy option values must not contain NUL characters")
        return value
