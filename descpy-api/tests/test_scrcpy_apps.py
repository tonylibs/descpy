"""Listing the apps of a device, with fake executables."""

import json

import pytest

from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter, parse_apps
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

SERIAL = "1A2B3C4D"
HEADER = "[server] INFO: List of apps:"
REAL_SCRCPY_5_OUTPUT = """\
scrcpy 5.0 <https://github.com/Genymobile/scrcpy>
INFO: ADB device found:
INFO:     --> (tcpip) emulator-5554                   device  sdk_gphone64_x86_64
[server] INFO: Device: [Google] google sdk_gphone64_x86_64 (Android 16)
[server] INFO: Processing Android apps... (this may take some time)
[server] INFO: List of apps:
 * Chrome                         com.android.chrome
 * Clock                          com.google.android.deskclock
 - Zalo                           com.zing.zalo
"""


def system(name: str, package: str) -> DeviceApp:
    return DeviceApp(name, package, AppKind.SYSTEM)


def user(name: str, package: str) -> DeviceApp:
    return DeviceApp(name, package, AppKind.USER)


def line(mark: str, name: str, package: str) -> str:
    """Return an app as scrcpy prints it, which counts UTF-16 units."""
    units = len(name.encode("utf-16-le")) // 2
    if units >= 30:
        return f" {mark} {name}\n{'':33} {package}"
    return f" {mark} {name}{' ' * (30 - units)} {package}"


def listing(*lines: str) -> str:
    return "\n".join([HEADER, *lines, ""])


def test_parses_the_real_output():
    assert parse_apps(REAL_SCRCPY_5_OUTPUT) == [
        system("Chrome", "com.android.chrome"),
        system("Clock", "com.google.android.deskclock"),
        user("Zalo", "com.zing.zalo"),
    ]


def test_parses_windows_line_ends():
    long_name = "x" * 30
    output = listing(line("-", long_name, "a.b"), line("*", "Chrome", "com.android.chrome"))
    assert parse_apps(output.replace("\n", "\r\n")) == [
        user(long_name, "a.b"),
        system("Chrome", "com.android.chrome"),
    ]


@pytest.mark.parametrize("length", [29, 30, 31])
def test_parses_a_long_name_between_two_short_ones(length):
    name = "Long name of an app that wraps on".replace(" ", "_")[:length]
    assert len(name) == length
    output = listing(line("-", "A", "a.a"), line("*", name, "b.b"), line("-", "C", "c.c"))
    assert parse_apps(output) == [user("A", "a.a"), system(name, "b.b"), user("C", "c.c")]


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("My Phone Companion", id="several-words"),
        pytest.param("2048 - The Game", id="digits-and-dash"),
        pytest.param("Files * Folders", id="star"),
        pytest.param("🎮 Games 👾", id="emoji"),
        pytest.param("🎮" * 15, id="only-emoji-that-wrap"),
        pytest.param("Điện thoại", id="vietnamese"),
        pytest.param("設定と連絡先", id="japanese"),
        pytest.param("com.example.name", id="looks-like-a-package"),
    ],
)
def test_parses_unusual_names(name):
    output = listing(line("-", name, "com.example.app"), line("*", "Next", "com.example.next"))
    assert parse_apps(output) == [user(name, "com.example.app"), system("Next", "com.example.next")]


def test_joins_a_name_with_a_line_break():
    output = listing(" - My\nPhone                       com.example.app", line("-", "B", "b.b"))
    assert parse_apps(output) == [user("My Phone", "com.example.app"), user("B", "b.b")]


def test_uses_the_package_of_an_app_without_a_name():
    output = listing(line("-", "", "a.b"), line("-", "  ", "c.d"))
    assert parse_apps(output) == [user("a.b", "a.b"), user("c.d", "c.d")]


@pytest.mark.parametrize("prefix", ["[server] ", "INFO: ", "WARN: ", "ERROR: "])
def test_a_log_line_ends_the_list(prefix):
    output = listing(line("-", "A", "a.a"), f"{prefix}something else happened")
    assert parse_apps(output) == [user("A", "a.a")]


def test_skips_an_entry_without_a_valid_package_and_does_not_log_its_text(caplog):
    output = listing(" - private name with/slash", line("-", "A", "a.a"), " - ")
    assert parse_apps(output) == [user("A", "a.a")]
    assert "skipped 2" in caplog.text
    assert "private" not in caplog.text


def test_keeps_the_first_of_a_repeated_package():
    output = listing(line("-", "A", "a.a"), line("-", "Again", "a.a"))
    assert parse_apps(output) == [user("A", "a.a")]


def test_an_empty_list_is_no_error():
    assert parse_apps(listing()) == []


@pytest.mark.parametrize("output", ["", "INFO: something", line("-", "A", "a.a")])
def test_output_without_a_list_is_an_error(output):
    with pytest.raises(ToolExecutionError, match="^scrcpy apps output could not be parsed$"):
        parse_apps(output)


@pytest.fixture
def adapter(tmp_path, fake_adb):
    """Make an adapter for a fake scrcpy."""

    def make(scrcpy, adb=None):
        manifest = tmp_path / "tools.json"
        paths = {"scrcpy": scrcpy, "adb": adb or fake_adb()}
        manifest.write_text(json.dumps({k: {"path": str(v)} for k, v in paths.items()}))
        runner = ProcessRunner(manifest)
        return ScrcpyAdapter(runner, AdbServer(runner), StartQueue(), PhoneSound())

    return make


@pytest.mark.anyio
async def test_asks_for_the_apps_of_the_device(adapter, fake_executable, fake_adb, spawned):
    adb = fake_adb()
    scrcpy = fake_executable(listing(line("-", "A", "a.a")))
    assert await adapter(scrcpy, adb).list_apps(SERIAL) == [user("A", "a.a")]
    args, kwargs, _process = spawned[0]
    assert args[0] == [str(scrcpy.resolve()), "--list-apps", f"--serial={SERIAL}"]
    # Without these, scrcpy could hang on Windows or stop the server of another adb.
    assert kwargs["env"]["SDL_WINDOWS_DETECT_DEVICE_HOTPLUG"] == "0"
    assert kwargs["env"]["ADB"] == str(adb.resolve())


@pytest.mark.anyio
async def test_failure_does_not_repeat_the_output(adapter, fake_executable, caplog):
    with pytest.raises(ToolExecutionError) as error:
        await adapter(fake_executable("private output", exit_code=1)).list_apps(SERIAL)
    assert str(error.value) == "scrcpy apps command failed with exit status 1"
    assert "private" not in caplog.text


@pytest.mark.anyio
async def test_stops_waiting(adapter, fake_executable, spawned, monkeypatch):
    monkeypatch.setattr("descpy_api.infrastructure.scrcpy.adapter.APPS_TIMEOUT_SECONDS", 0.05)
    with pytest.raises(ToolExecutionError, match="timed out"):
        await adapter(fake_executable(sleep=True)).list_apps(SERIAL)
    [(_args, _kwargs, process)] = spawned
    assert process.poll() is not None


@pytest.mark.anyio
async def test_needs_both_tools(adapter, fake_executable, tmp_path, spawned):
    missing = tmp_path / "missing.exe"
    with pytest.raises(ToolUnavailableError, match="adb unavailable"):
        await adapter(fake_executable(), missing).list_apps(SERIAL)
    with pytest.raises(ToolUnavailableError, match="scrcpy unavailable"):
        await adapter(missing).list_apps(SERIAL)
    assert spawned == []
