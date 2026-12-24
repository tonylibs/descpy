"""Listing the displays of a device, with fake executables."""

import json

import pytest

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.domain.scrcpy.entities import Display
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter, parse_displays
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

SERIAL = "1A2B3C4D"
REAL_SCRCPY_5_OUTPUT = """\
scrcpy 5.0 <https://github.com/Genymobile/scrcpy>
INFO: ADB device found:
INFO:     --> (tcpip) emulator-5554                   device  sdk_gphone64_x86_64
[server] INFO: Device: [Google] google sdk_gphone64_x86_64 (Android 16)
[server] INFO: List of displays:
    --display-id=0    (1080x2400)
    --display-id=2    (1280x720)
"""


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


def test_parses_the_real_output():
    assert parse_displays(REAL_SCRCPY_5_OUTPUT) == [Display(0, "1080x2400"), Display(2, "1280x720")]


def test_parses_windows_line_ends_and_unknown_sizes():
    output = "    --display-id=0    (1080x2400)\r\n    --display-id=7    (size unknown)\r\n"
    assert parse_displays(output) == [Display(0, "1080x2400"), Display(7, None)]


@pytest.mark.parametrize("output", ["", "INFO: List of displays:\n    (none)", "--display-id=x"])
def test_output_without_a_display_is_an_error(output):
    with pytest.raises(ToolExecutionError, match="^scrcpy displays output could not be parsed$"):
        parse_displays(output)


@pytest.mark.anyio
async def test_asks_for_the_displays_of_the_device(adapter, fake_executable, fake_adb, spawned):
    adb = fake_adb()
    scrcpy = fake_executable("    --display-id=0    (1080x2400)")
    assert await adapter(scrcpy, adb).list_displays(SERIAL) == [Display(0, "1080x2400")]
    [(args, kwargs, _process)] = spawned
    assert args[0] == [str(scrcpy.resolve()), "--list-displays", f"--serial={SERIAL}"]
    # Without these, scrcpy could hang on Windows or stop the server of another adb.
    assert kwargs["env"]["SDL_WINDOWS_DETECT_DEVICE_HOTPLUG"] == "0"
    assert kwargs["env"]["ADB"] == str(adb.resolve())
    assert kwargs["env"].keys() >= {"PATH"}


@pytest.mark.anyio
async def test_failure_does_not_repeat_the_output(adapter, fake_executable):
    with pytest.raises(ToolExecutionError) as error:
        await adapter(fake_executable("private output", exit_code=1)).list_displays(SERIAL)
    assert str(error.value) == "scrcpy displays command failed with exit status 1"


@pytest.mark.anyio
async def test_stops_waiting(adapter, fake_executable, spawned, monkeypatch):
    monkeypatch.setattr("descpy_api.infrastructure.scrcpy.adapter.DISPLAYS_TIMEOUT_SECONDS", 0.05)
    with pytest.raises(ToolExecutionError, match="timed out"):
        await adapter(fake_executable(sleep=True)).list_displays(SERIAL)
    [(_args, _kwargs, process)] = spawned
    assert process.poll() is not None


@pytest.mark.anyio
async def test_needs_adb(adapter, fake_executable, tmp_path, spawned):
    with pytest.raises(ToolUnavailableError, match="adb unavailable"):
        await adapter(fake_executable(), tmp_path / "missing.exe").list_displays(SERIAL)
    assert spawned == []


@pytest.mark.anyio
async def test_launches_with_options(adapter, fake_executable, fake_adb, spawned):
    adb = fake_adb()
    scrcpy = fake_executable(sleep=True)
    await adapter(scrcpy, adb).launch(ScrcpyOptions(serial=SERIAL, no_audio=True))
    [(args, kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0] == [str(scrcpy.resolve()), "--no-audio", f"--serial={SERIAL}"]
    assert kwargs["env"]["ADB"] == str(adb.resolve())
