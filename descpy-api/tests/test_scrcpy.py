import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.domain.scrcpy.entities import ScrcpyVersion
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import (
    ScrcpyAdapter,
    build_launch_args,
    get_scrcpy_version,
    launch_scrcpy,
    parse_version,
)
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

ADB = Path("tools/adb.exe")
RUNNER = ProcessRunner()
REAL_SCRCPY_5_OUTPUT = (
    "scrcpy 5.0 <https://github.com/Genymobile/scrcpy>\n"
    "\n"
    "Dependencies (compiled / linked):\n"
    " - SDL: 3.2.0 / 3.2.0\n"
    " - libavcodec: 62.0 / 62.0"
)


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        pytest.param(REAL_SCRCPY_5_OUTPUT, "5.0", id="real-5.0-output"),
        pytest.param("\n \n scrcpy 5.0\n", "5.0", id="leading-blank-lines"),
        pytest.param("scrcpy 3.3.4", "3.3.4", id="three-part-version"),
        pytest.param("scrcpy 5.0-rc1", "5.0-rc1", id="pre-release-suffix"),
    ],
)
def test_parse_version_extracts_version(output, expected):
    assert parse_version(output) == expected


@pytest.mark.parametrize("output", ["", "\n", "hello", "hello\nscrcpy 5.0", "scrcpy"])
def test_parse_version_rejects_unrecognized_output(output):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        parse_version(output)


@pytest.mark.anyio
async def test_run_returns_version_and_resolved_path(fake_executable):
    path = fake_executable("scrcpy 5.0\ndependencies")
    result = await get_scrcpy_version(RUNNER, path)
    assert result.version == "5.0"
    assert result.path == path.resolve()


@pytest.mark.anyio
async def test_adapter_uses_the_binary_of_the_manifest(fake_executable, tmp_path):
    path = fake_executable("scrcpy 5.0")
    manifest = tmp_path / "tools.json"
    manifest.write_text(json.dumps({"scrcpy": {"path": str(path)}}))
    runner = ProcessRunner(manifest)
    result = await ScrcpyAdapter(
        runner, AdbServer(runner), StartQueue(), PhoneSound()
    ).get_version()
    assert result == ScrcpyVersion(version="5.0", path=path.resolve())


@pytest.mark.anyio
async def test_run_hides_console_and_closes_stdin(fake_executable, spawned):
    await get_scrcpy_version(RUNNER, fake_executable())
    [(args, kwargs, _process)] = spawned
    assert args[0][1:] == ["--version"]
    assert kwargs["stdin"] == subprocess.DEVNULL
    assert kwargs["stderr"] == subprocess.PIPE
    expected_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert kwargs["creationflags"] == expected_flags


@pytest.mark.anyio
async def test_run_nonzero_exit_raises_with_status(fake_executable):
    with pytest.raises(ToolExecutionError, match="exit status 7"):
        await get_scrcpy_version(RUNNER, fake_executable("private output", exit_code=7))


@pytest.mark.anyio
async def test_run_timeout_raises_and_kills_process(fake_executable, spawned):
    with pytest.raises(ToolExecutionError, match="timed out"):
        await get_scrcpy_version(RUNNER, fake_executable(sleep=True), timeout=0.05)
    [(_args, _kwargs, process)] = spawned
    assert process.poll() is not None


@pytest.mark.anyio
async def test_run_unstartable_binary_raises_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="unavailable"):
        await get_scrcpy_version(RUNNER, tmp_path / "missing.exe")


@pytest.mark.anyio
async def test_run_unrecognized_output_raises(fake_executable):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        await get_scrcpy_version(RUNNER, fake_executable("hello"))


@pytest.mark.anyio
async def test_launch_returns_while_process_is_running(fake_executable, spawned):
    await launch_scrcpy(RUNNER, fake_executable(sleep=True), ["--max-size=1024"], adb=ADB)
    [(args, _kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0][1:] == ["--max-size=1024"]


@pytest.mark.anyio
async def test_launch_hides_console_and_detaches_streams(fake_executable, spawned):
    await launch_scrcpy(RUNNER, fake_executable(), [], adb=ADB)
    [(_args, kwargs, _process)] = spawned
    # Nobody reads the output, so a pipe would eventually block scrcpy.
    for stream in ("stdin", "stdout", "stderr"):
        assert kwargs[stream] == subprocess.DEVNULL
    expected_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert kwargs["creationflags"] == expected_flags


@pytest.mark.anyio
async def test_launch_disables_sdl_device_detection(fake_executable, spawned, monkeypatch):
    # With detection on, scrcpy can hang instead of exiting (see ADR-0003).
    monkeypatch.setenv("SDL_WINDOWS_DETECT_DEVICE_HOTPLUG", "1")
    monkeypatch.setenv("DESCPY_TEST_INHERITED", "kept")
    await launch_scrcpy(RUNNER, fake_executable(), [], adb=ADB)
    [(_args, kwargs, _process)] = spawned
    assert kwargs["env"]["SDL_WINDOWS_DETECT_DEVICE_HOTPLUG"] == "0"
    assert kwargs["env"]["DESCPY_TEST_INHERITED"] == "kept"


@pytest.mark.anyio
async def test_launch_makes_scrcpy_use_the_given_adb(fake_executable, spawned, monkeypatch):
    monkeypatch.setenv("ADB", "other-adb")
    monkeypatch.setenv("DESCPY_TEST_MARKER", "kept")
    await launch_scrcpy(RUNNER, fake_executable(), [], adb=ADB)
    [(_args, kwargs, _process)] = spawned
    assert kwargs["env"]["ADB"] == str(ADB.resolve())
    assert kwargs["env"]["DESCPY_TEST_MARKER"] == "kept"


@pytest.mark.anyio
async def test_launch_reaps_process_after_it_exits(fake_executable, spawned):
    await launch_scrcpy(RUNNER, fake_executable(), [], adb=ADB)
    [(_args, _kwargs, process)] = spawned
    # `returncode` is only set by a wait or poll, and this test makes neither.
    deadline = time.monotonic() + 10
    while process.returncode is None and time.monotonic() < deadline:
        time.sleep(0.02)
    assert process.returncode == 0


@pytest.mark.anyio
async def test_launch_unstartable_binary_raises_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="could not be started"):
        await launch_scrcpy(RUNNER, tmp_path / "missing.exe", [], adb=ADB)


# cmd.exe runs a batch file, and would take parts of a phone's text for commands.


@pytest.mark.anyio
@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has batch files")
@pytest.mark.parametrize("name", ['x" & echo.>{marker} & rem ', "x&echo.>{marker}"])
@pytest.mark.parametrize("no_audio", [False, True], ids=["with-sound", "without-sound"])
async def test_a_title_runs_no_command_when_scrcpy_is_a_batch_file(tmp_path, name, no_audio):
    marker, done = tmp_path / "marker", tmp_path / "done"
    scrcpy = tmp_path / "scrcpy.cmd"
    scrcpy.write_text(f"@echo off\nset args=%*\necho.>{done}\n", encoding="utf-8")
    manifest = tmp_path / "tools.json"
    tool = {"path": str(scrcpy)}
    manifest.write_text(json.dumps({"scrcpy": tool, "adb": tool}), encoding="utf-8")
    sound = PhoneSound()
    runner = ProcessRunner(manifest)
    adapter = ScrcpyAdapter(runner, AdbServer(runner), StartQueue(), sound)

    title = name.format(marker=marker)
    await adapter.launch(ScrcpyOptions(window_title=title, no_audio=no_audio))
    await sound.close()

    deadline = time.monotonic() + 10
    while not done.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert done.exists()
    # The injected command would come after the batch file.
    time.sleep(0.5)
    assert not marker.exists()


@pytest.mark.parametrize(
    ("binary", "title"),
    [
        ("scrcpy.exe", 'Tom & "Jerry" 100% 🎵'),
        ("scrcpy", 'Tom & "Jerry" 100% 🎵'),
        ("scrcpy.CMD", "Tom    Jerry  100  🎵"),
        ("scrcpy.bat", "Tom    Jerry  100  🎵"),
    ],
)
def test_only_a_batch_file_gets_a_simpler_title(binary, title):
    options = ScrcpyOptions(serial="1A2B", window_title='Tom & "Jerry" 100% 🎵')
    args = build_launch_args(Path(binary), options)
    assert args == ["--serial=1A2B", f"--window-title={title}"]
