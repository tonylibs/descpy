import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from scrcpy_inventory import OPTIONS, SWITCH_FIELDS, expected_arg, field_name, sample_value

from descpy_api.domain.scrcpy.options import SCRCPY_CLI_VERSION, ScrcpyOptions
from descpy_api.infrastructure.core.process_runner import NO_WINDOW_FLAGS
from descpy_api.infrastructure.scrcpy import command as command_module
from descpy_api.infrastructure.scrcpy.command import (
    build_scrcpy_args,
    build_scrcpy_command,
    format_scrcpy_command,
)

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


def run_quietly(command: list[str] | str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        command,
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=5,
        creationflags=NO_WINDOW_FLAGS,
    )


@pytest.mark.parametrize("item", OPTIONS, ids=lambda item: item["option"])
def test_every_option_serializes_to_one_argument(item):
    value = sample_value(item)
    options = ScrcpyOptions(**{field_name(item["option"]): value})
    assert build_scrcpy_args(options) == [expected_arg(item, value)]


@pytest.mark.parametrize("name", SWITCH_FIELDS)
def test_false_switches_are_omitted(name):
    assert build_scrcpy_args(ScrcpyOptions(**{name: False})) == []


def test_defaults_emit_nothing():
    assert build_scrcpy_args(ScrcpyOptions()) == []


def test_arguments_are_ordered_by_field_name():
    items = {field_name(item["option"]): item for item in OPTIONS}
    values = {name: sample_value(item) for name, item in items.items()}
    expected = [expected_arg(items[name], values[name]) for name in sorted(values)]
    assert build_scrcpy_args(ScrcpyOptions(**values)) == expected
    assert build_scrcpy_args(ScrcpyOptions(**dict(reversed(values.items())))) == expected


@pytest.mark.parametrize("field", ["tcpip", "new_display"])
@pytest.mark.parametrize("value,emitted", [(None, False), (False, False), (True, True)])
def test_optional_bare_flags(field, value, emitted):
    assert build_scrcpy_args(ScrcpyOptions(**{field: value})) == (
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
    assert build_scrcpy_args(ScrcpyOptions(pause_on_exit=value)) == expected


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("max_fps", 0, "--max-fps=0.0"),
        ("max_fps", 60, "--max-fps=60.0"),
        ("angle", -45, "--angle=-45.0"),
        ("camera_zoom", 0, "--camera-zoom=0.0"),
    ],
)
def test_integer_float_values_are_emitted_as_floats(field, value, expected):
    assert build_scrcpy_args(ScrcpyOptions(**{field: value})) == [expected]


def test_short_and_renamed_flags():
    options = ScrcpyOptions(keyboard_hid=True, mouse_hid=True, gamepad_hid=True, show_help=True)
    assert build_scrcpy_args(options) == ["-G", "-K", "-M", "--help"]


def test_building_is_pure(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("building a command must not discover binaries or perform I/O")

    for name in ("resolve", "exists", "is_file", "stat", "open"):
        monkeypatch.setattr(Path, name, forbidden)
    monkeypatch.setattr(shutil, "which", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    command = build_scrcpy_command(Path("not-installed/scrcpy"), ScrcpyOptions(record="new.mkv"))
    assert command == [str(Path("not-installed/scrcpy")), "--record=new.mkv"]
    assert format_scrcpy_command(command)


@pytest.mark.parametrize("text", TEXT_VALUES)
def test_text_argument_is_preserved(text):
    assert build_scrcpy_args(ScrcpyOptions(window_title=text)) == [f"--window-title={text}"]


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
    monkeypatch.setattr(command_module, "sys", SimpleNamespace(platform=host))
    args = ["scrcpy", "--window-title=My phone"]
    assert format_scrcpy_command(args) == format_scrcpy_command(args, platform=platform)


def test_binary_path_with_nul_is_rejected():
    with pytest.raises(ValueError, match="binary path"):
        build_scrcpy_command(Path("bad\x00path"), ScrcpyOptions())


@pytest.mark.parametrize(
    "command,platform,error",
    [
        (["bad\x00arg"], None, ValueError),
        (["scrcpy"], "cmd", ValueError),
        ("scrcpy --no-audio", None, TypeError),
    ],
)
def test_formatter_rejects_invalid_input(command, platform, error):
    with pytest.raises(error):
        format_scrcpy_command(command, platform=platform)


def test_real_process_receives_generated_arguments(tmp_path):
    recorder = tmp_path / "record arguments.py"
    recorder.write_text(
        "import json, sys\nprint(json.dumps(sys.argv[1:], ensure_ascii=True))\n", encoding="utf-8"
    )
    args = build_scrcpy_args(
        ScrcpyOptions(
            window_title=" ".join(TEXT_VALUES),
            record=r"C:\recordings\phone's video.mkv",
            new_display=True,
            pause_on_exit=False,
        )
    )
    command = [*build_scrcpy_command(Path(sys.executable), ScrcpyOptions()), str(recorder), *args]
    assert json.loads(run_quietly(command).stdout) == args
    if sys.platform == "win32":
        # Let the Windows process parser independently verify the preview quotes.
        preview = format_scrcpy_command(command, platform="windows")
        assert json.loads(run_quietly(preview).stdout) == args


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
def test_real_scrcpy_help_matches_inventory():
    command = build_scrcpy_command(Path(shutil.which("scrcpy")), ScrcpyOptions(show_help=True))
    output = run_quietly(command).stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    if not output.startswith(f"scrcpy {SCRCPY_CLI_VERSION} "):
        pytest.skip(f"option inventory is pinned to scrcpy {SCRCPY_CLI_VERSION}")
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
    assert actual == {item["option"]: item["mode"] for item in OPTIONS}


def test_build_mirror_arguments():
    options = ScrcpyOptions(max_size=1024, no_audio=True, window_title="My phone")
    assert build_scrcpy_args(options) == [
        "--max-size=1024",
        "--no-audio",
        "--window-title=My phone",
    ]
