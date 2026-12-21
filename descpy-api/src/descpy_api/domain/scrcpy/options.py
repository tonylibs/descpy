"""Typed options for the pinned scrcpy 5.0 CLI, independent of HTTP and the OS.

Bounds, bitrates and port ranges follow app/src/cli.c, and forbidden characters follow
app/src/server.c; other compound syntax follows the Android server parsers.
Defaults mean "do not pass this option", leaving scrcpy in charge of its defaults.
"""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from ipaddress import IPv4Address, IPv6Address
from types import MappingProxyType
from typing import Annotated, Any, Literal, Self, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.fields import FieldInfo

SCRCPY_CLI_VERSION = "5.0"

_I32_MAX = 2**31 - 1
_U16_MAX = 65535
_FLT_MAX = 3.4028234663852886e38  # C FLT_MAX, the largest finite float32

CliMode = Literal["switch", "value", "optional", "optional_bool"]


@dataclass(frozen=True)
class CliOption:
    """How a model field maps to one scrcpy CLI option.

    - ``switch``: True emits the bare flag; False omits it.
    - ``value``: a value emits ``flag=value``.
    - ``optional``: True emits the bare flag, a string emits ``flag=value``.
    - ``optional_bool``: a boolean emits ``flag=true`` or ``flag=false``, a string
      emits ``flag=value``.

    ``None`` always omits the option. ``flag`` defaults to the field name as a long option.
    """

    mode: CliMode
    flag: str | None = None

    def for_field(self, name: str) -> Self:
        return replace(self, flag=self.flag or "--" + name.replace("_", "-"))


def reject_nul(text: str, what: str) -> str:
    """Return text, or raise ValueError if it holds NUL, which no process argument can carry."""
    if "\x00" in text:
        raise ValueError(f"{what} must not contain NUL characters")
    return text


# Validators for compound CLI strings. Each returns its input unchanged, so the
# value passed to scrcpy is exactly what the caller supplied.

# scrcpy parses bitrates and ports with strtol(..., 0), which reads a leading zero as octal.
_DECIMAL = r"(0|[1-9][0-9]*)"
_BIT_RATE_RE = re.compile(rf"{_DECIMAL}([KMkm]?)")
_BIT_RATE_UNITS = {"": 1, "k": 1000, "m": 1_000_000}
_SIZE_RE = re.compile(r"([0-9]+)x([0-9]+)")
_CROP_RE = re.compile(r"([0-9]+):([0-9]+):([0-9]+):([0-9]+)")
_DIGITS_RE = re.compile(r"[0-9]+")
_PORT_RANGE_RE = re.compile(rf"{_DECIMAL}(?::{_DECIMAL})?")
_IPV6_HOST_RE = re.compile(r"\[([^]]+)\](?::([0-9]+))?")
_HOST_RE = re.compile(r"([^\s:/+\[\]]+)(?::([0-9]+))?")
_IPV4_LIKE_RE = re.compile(r"[0-9.]+")
_RATIO_RE = re.compile(r"([0-9]+):([0-9]+)")
_INT_RE = re.compile(r"[+-]?[0-9]+")
# Python's float() also accepts underscores and Unicode digits; the Android parser does not.
_FLOAT_RE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_CODEC_INT_BITS = {"int": 32, "long": 64}
# scrcpy passes these values to `adb shell` unescaped, so validate_string() in
# app/src/server.c rejects the characters that are special to a shell.
_SHELL_CHARS = frozenset(" ;'\"*$?&`#\\|<>[]{}()!~\r\n")
_SHORTCUT_MOD = "|".join(("lctrl", "rctrl", "lalt", "ralt", "lsuper", "rsuper"))


def _positive_i32(number: int, what: str) -> int:
    if not 0 < number <= _I32_MAX:
        raise ValueError(f"{what} must be between 1 and {_I32_MAX}")
    return number


def _nonnegative_i32(number: int, what: str) -> int:
    if not 0 <= number <= _I32_MAX:
        raise ValueError(f"{what} must be between 0 and {_I32_MAX}")
    return number


def _u16(number: int, what: str) -> int:
    if not 0 <= number <= _U16_MAX:
        raise ValueError(f"{what} must be between 0 and {_U16_MAX}")
    return number


def _parse_float(text: str) -> float:
    if not _FLOAT_RE.fullmatch(text):
        raise ValueError("expected a decimal float")
    number = float(text)
    if not math.isfinite(number) or abs(number) > _FLT_MAX:
        raise ValueError("float must be finite and in float32 range")
    return number


def _bit_rate(value: int | str) -> int | str:
    if isinstance(value, int):
        return value  # Bounded by NonNegI32.
    match = _BIT_RATE_RE.fullmatch(value)
    if match is None:
        raise ValueError("expected an integer without leading zeros and an optional K or M suffix")
    number, suffix = match.groups()
    _nonnegative_i32(int(number) * _BIT_RATE_UNITS[suffix.lower()], "bitrate")
    return value


def _size(value: str) -> str:
    match = _SIZE_RE.fullmatch(value)
    if match is None:
        raise ValueError("expected widthxheight")
    for part in match.groups():
        _positive_i32(int(part), "dimension")
    return value


def _crop(value: str) -> str:
    match = _CROP_RE.fullmatch(value)
    if match is None:
        raise ValueError("expected width:height:x:y")
    width, height, x, y = map(int, match.groups())
    _positive_i32(width, "crop width")
    _positive_i32(height, "crop height")
    _nonnegative_i32(x, "crop x offset")
    _nonnegative_i32(y, "crop y offset")
    return value


def _new_display(value: str) -> str:
    size, separator, dpi = value.partition("/")
    if not size and not separator:
        raise ValueError("use True for a new display with default dimensions")
    if size:
        _size(size)
    if separator:
        if not _DIGITS_RE.fullmatch(dpi):
            raise ValueError("expected an integer display DPI after /")
        _positive_i32(int(dpi), "display DPI")
    return value


def _port_range(value: str) -> str:
    match = _PORT_RANGE_RE.fullmatch(value)
    if match is None:
        raise ValueError("expected port or port:port, without leading zeros")
    # scrcpy accepts both ascending and descending ranges.
    for port in match.groups():
        if port is not None:
            _u16(int(port), "port")
    return value


def _tcpip(value: str) -> str:
    address = value.removeprefix("+")
    if match := _IPV6_HOST_RE.fullmatch(address):
        IPv6Address(match[1])
    elif match := _HOST_RE.fullmatch(address):
        if _IPV4_LIKE_RE.fullmatch(match[1]):
            IPv4Address(match[1])
    else:
        raise ValueError("expected host, host:port, [IPv6] or [IPv6]:port, optionally after +")
    if match[2] is not None:
        _u16(int(match[2]), "TCP/IP port")
    return value


def _ipv4(value: str) -> str:
    IPv4Address(value)
    return value


def _camera_ar(value: str) -> str:
    if value == "sensor":
        return value
    if match := _RATIO_RE.fullmatch(value):
        for part in match.groups():
            _positive_i32(int(part), "aspect ratio component")
    elif ":" in value:
        raise ValueError("expected sensor, width:height, or a positive ratio")
    elif _parse_float(value) <= 0:
        raise ValueError("aspect ratio must be positive")
    return value


def _server_param(value: str) -> str:
    if not _SHELL_CHARS.isdisjoint(value):
        raise ValueError("must not contain spaces, line breaks or shell characters")
    return value


def _check_codec_option(item: str) -> None:
    key_type, separator, raw = item.partition("=")
    key, colon, kind = key_type.partition(":")
    if not separator or not key:
        raise ValueError("codec options require key[:type]=value")
    kind = kind if colon else "int"
    if kind in _CODEC_INT_BITS:
        if not _INT_RE.fullmatch(raw):
            raise ValueError("codec integer value is invalid")
        limit = 2 ** (_CODEC_INT_BITS[kind] - 1)
        if not -limit <= int(raw) < limit:
            raise ValueError(f"codec {kind} value is out of range")
    elif kind == "float":
        _parse_float(raw)
    elif kind != "string":
        raise ValueError("codec type must be int, long, float, or string")


def _codec_options(value: str) -> str:
    # Upstream can escape a comma with a backslash, but ServerParam forbids backslashes.
    # As upstream, an empty value has no items and one trailing comma is ignored.
    if value:
        for item in value.removesuffix(",").split(","):
            _check_codec_option(item)
    return value


def _size_alignment(value: int) -> int:
    # Not a Literal: strict Literal[1, ...] still accepts True and 1.0.
    if value not in {1, 2, 4, 8, 16}:
        raise ValueError("alignment must be 1, 2, 4, 8, or 16")
    return value


# Value types.

U16 = Annotated[int, Field(ge=0, le=_U16_MAX)]
NonNegI32 = Annotated[int, Field(ge=0, le=_I32_MAX)]
PositiveI32 = Annotated[int, Field(ge=1, le=_I32_MAX)]
BufferMs = Annotated[int, Field(ge=0, le=3_600_000)]
AudioOutputBufferMs = Annotated[int, Field(ge=0, le=1000)]
ScreenOffTimeoutS = Annotated[int, Field(ge=0, le=_I32_MAX // 1000)]
Float32 = Annotated[float, Field(ge=-_FLT_MAX, le=_FLT_MAX, allow_inf_nan=False)]
NonNegFloat32 = Annotated[Float32, Field(ge=0)]
WindowPosition = Annotated[int, Field(ge=-32767, le=32767)] | Literal["auto"]
SizeAlignment = Annotated[int, AfterValidator(_size_alignment)]

BitRate = Annotated[NonNegI32 | str, AfterValidator(_bit_rate)]
Size = Annotated[str, AfterValidator(_size)]
Crop = Annotated[str, AfterValidator(_crop)]
NewDisplay = Annotated[str, AfterValidator(_new_display)]
PortRange = Annotated[str, AfterValidator(_port_range)]
Tcpip = Annotated[str, AfterValidator(_tcpip)]
Ipv4 = Annotated[str, AfterValidator(_ipv4)]
CameraAR = Annotated[str, AfterValidator(_camera_ar)]
ServerParam = Annotated[str, AfterValidator(_server_param)]
CodecOptions = Annotated[ServerParam, AfterValidator(_codec_options)]
RecordPath = Annotated[str, Field(min_length=1)]
CaptureOrientation = Annotated[str, Field(pattern=r"^(?:@|@?(?:flip)?(?:0|90|180|270))$")]
MouseBind = Annotated[str, Field(pattern=r"^[+bhsn-]{4}(?::[+bhsn-]{4})?$")]
ShortcutMod = Annotated[str, Field(pattern=rf"^(?:{_SHORTCUT_MOD})(?:,(?:{_SHORTCUT_MOD}))*$")]
BackgroundColor = Annotated[str, Field(pattern=r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")]

AudioCodec = Literal["opus", "aac", "flac", "raw"]
AudioSource = Literal[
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
CameraFacing = Literal["front", "back", "external"]
DisplayImePolicy = Literal["local", "fallback", "hide"]
GamepadMode = Literal["disabled", "uhid", "aoa"]
HwDecoder = Literal["auto", "disabled", "vaapi", "d3d11va", "videotoolbox"]
InputMode = Literal["disabled", "sdk", "uhid", "aoa"]
Orientation = Literal["0", "90", "180", "270", "flip0", "flip90", "flip180", "flip270"]
PauseOnExit = bool | Literal["if-error"]
RecordFormat = Literal["mp4", "mkv", "m4a", "mka", "opus", "aac", "flac", "wav"]
RecordOrientation = Literal["0", "90", "180", "270"]
RenderFit = Literal["letterbox", "stretched", "unscaled"]
Verbosity = Literal["verbose", "debug", "info", "warn", "error"]
VideoCodec = Literal["h264", "h265", "av1", "vp8", "vp9"]
VideoSource = Literal["display", "camera"]

# Field shapes, one per CLI mode.

_T = TypeVar("_T")
Switch = Annotated[bool, CliOption("switch")]
Value = Annotated[_T | None, CliOption("value")]
OptionalValue = Annotated[bool | _T | None, CliOption("optional")]


class ScrcpyOptions(BaseModel):
    """Immutable, strict options for scrcpy 5.0; combinations are validated by scrcpy.

    Field names are long option names in snake_case, except ``show_help`` (``--help``)
    and ``keyboard_hid``, ``mouse_hid`` and ``gamepad_hid`` (the short-only ``-K``,
    ``-M`` and ``-G``).

    This is not an HTTP allowlist. A caller executing these options must authorize
    side effects such as recordings, device settings changes, and adb operations.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    always_on_top: Switch = False
    angle: Value[Float32] = None
    audio_bit_rate: Value[BitRate] = None
    audio_buffer: Value[BufferMs] = None
    audio_codec: Value[AudioCodec] = None
    audio_codec_options: Value[CodecOptions] = None
    audio_dup: Switch = False
    audio_encoder: Value[ServerParam] = None
    audio_output_buffer: Value[AudioOutputBufferMs] = None
    audio_source: Value[AudioSource] = None
    background_color: Value[BackgroundColor] = None
    camera_ar: Value[CameraAR] = None
    camera_facing: Value[CameraFacing] = None
    camera_fps: Value[U16] = None
    camera_high_speed: Switch = False
    camera_id: Value[ServerParam] = None
    camera_size: Value[Size] = None
    camera_torch: Switch = False
    camera_zoom: Value[NonNegFloat32] = None
    capture_orientation: Value[CaptureOrientation] = None
    crop: Value[Crop] = None
    disable_screensaver: Switch = False
    display_id: Value[NonNegI32] = None
    display_ime_policy: Value[DisplayImePolicy] = None
    display_orientation: Value[Orientation] = None
    flex_display: Switch = False
    force_adb_forward: Switch = False
    fullscreen: Switch = False
    gamepad: Value[GamepadMode] = None
    gamepad_hid: Annotated[bool, CliOption("switch", "-G")] = False
    hwdec: Value[HwDecoder] = None
    ignore_video_encoder_constraints: Switch = False
    keep_active: Switch = False
    keyboard: Value[InputMode] = None
    keyboard_hid: Annotated[bool, CliOption("switch", "-K")] = False
    kill_adb_on_close: Switch = False
    legacy_paste: Switch = False
    list_apps: Switch = False
    list_camera_sizes: Switch = False
    list_cameras: Switch = False
    list_displays: Switch = False
    list_encoders: Switch = False
    max_fps: Value[NonNegFloat32] = None
    max_size: Value[U16] = None
    min_size_alignment: Value[SizeAlignment] = None
    mouse: Value[InputMode] = None
    mouse_bind: Value[MouseBind] = None
    mouse_hid: Annotated[bool, CliOption("switch", "-M")] = False
    new_display: OptionalValue[NewDisplay] = None
    no_audio: Switch = False
    no_audio_playback: Switch = False
    no_cleanup: Switch = False
    no_clipboard_autosync: Switch = False
    no_control: Switch = False
    no_downsize_on_error: Switch = False
    no_key_repeat: Switch = False
    no_mipmaps: Switch = False
    no_mouse_hover: Switch = False
    no_playback: Switch = False
    no_power_on: Switch = False
    no_terminal_title: Switch = False
    no_vd_destroy_content: Switch = False
    no_vd_system_decorations: Switch = False
    no_video: Switch = False
    no_video_playback: Switch = False
    no_window: Switch = False
    no_window_aspect_ratio_lock: Switch = False
    orientation: Value[Orientation] = None
    otg: Switch = False
    pause_on_exit: Annotated[PauseOnExit | None, CliOption("optional_bool")] = None
    port: Value[U16 | PortRange] = None
    power_off_on_close: Switch = False
    prefer_text: Switch = False
    print_fps: Switch = False
    push_target: Value[str] = None
    raw_key_events: Switch = False
    record: Value[RecordPath] = None
    record_format: Value[RecordFormat] = None
    record_orientation: Value[RecordOrientation] = None
    render_driver: Value[str] = None
    render_fit: Value[RenderFit] = None
    require_audio: Switch = False
    screen_off_timeout: Value[ScreenOffTimeoutS] = None
    select_tcpip: Switch = False
    select_usb: Switch = False
    serial: Value[str] = None
    shortcut_mod: Value[ShortcutMod] = None
    show_help: Annotated[bool, CliOption("switch", "--help")] = False
    show_touches: Switch = False
    start_app: Value[str] = None
    stay_awake: Switch = False
    tcpip: OptionalValue[Tcpip] = None
    time_limit: Value[NonNegI32] = None
    tunnel_host: Value[Ipv4] = None
    tunnel_port: Value[U16] = None
    turn_screen_off: Switch = False
    v4l2_buffer: Value[BufferMs] = None
    v4l2_sink: Value[str] = None
    verbosity: Value[Verbosity] = None
    version: Switch = False
    video_bit_rate: Value[BitRate] = None
    video_buffer: Value[BufferMs] = None
    video_codec: Value[VideoCodec] = None
    video_codec_options: Value[CodecOptions] = None
    video_encoder: Value[ServerParam] = None
    video_source: Value[VideoSource] = None
    window_borderless: Switch = False
    window_height: Value[U16] = None
    window_title: Value[str] = None
    window_width: Value[U16] = None
    window_x: Value[WindowPosition] = None
    window_y: Value[WindowPosition] = None

    @field_validator("*", mode="before")
    @classmethod
    def _reject_nul(cls, value: Any) -> Any:
        if isinstance(value, str):
            reject_nul(value, "scrcpy option values")
        return value


def _cli_option(name: str, field: FieldInfo) -> CliOption:
    options = [item for item in field.metadata if isinstance(item, CliOption)]
    if len(options) != 1:
        raise TypeError(f"field {name} needs exactly one CliOption")
    return options[0].for_field(name)


CLI_OPTIONS: Mapping[str, CliOption] = MappingProxyType(
    {name: _cli_option(name, field) for name, field in sorted(ScrcpyOptions.model_fields.items())}
)
"""Each field's CLI option, with its flag resolved, in argument order (by field name)."""
