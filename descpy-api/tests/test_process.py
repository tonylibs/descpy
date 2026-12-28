import asyncio
import contextlib
import ctypes
import os
import queue
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.core import process_runner
from descpy_api.infrastructure.core.process_runner import ProcessRunner

PYTHON = Path(sys.executable)
OWNING_SIDECAR = Path(__file__).with_name("owning_sidecar.py")


def run(path, args=(), timeout=10.0):
    call = ProcessRunner().run(path, args, tool="adb", command="devices", timeout=timeout)
    return asyncio.run(call)


def test_returns_stdout_without_stderr():
    code = "import sys; print('listed'); print('daemon not running', file=sys.stderr)"
    assert run(PYTHON, ["-c", code]).strip() == "listed"


def test_decodes_utf8_and_replaces_invalid_bytes():
    code = "import sys; sys.stdout.buffer.write('Điện thoại '.encode() + b'\\xff')"
    assert run(PYTHON, ["-c", code]) == "Điện thoại �"


def test_hides_console_and_closes_stdin(fake_executable, spawned):
    run(fake_executable())
    [(_args, kwargs, _process)] = spawned
    assert kwargs["stdin"] == subprocess.DEVNULL
    expected_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert kwargs["creationflags"] == expected_flags


def test_nonzero_exit_reports_status_without_output(fake_executable):
    with pytest.raises(ToolExecutionError) as error:
        run(fake_executable("private output", exit_code=7))
    assert str(error.value) == "adb devices command failed with exit status 7"


def test_timeout_kills_process(fake_executable, spawned):
    with pytest.raises(ToolExecutionError, match="^adb devices command timed out$"):
        run(fake_executable(sleep=True), timeout=0.05)
    [(_args, _kwargs, process)] = spawned
    assert process.poll() is not None


def test_unstartable_binary_is_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="^adb unavailable: binary could not"):
        run(tmp_path / "missing.exe")


# Watched launch


def watch(path, seconds):
    return ProcessRunner().launch_watched(path, [], tool="scrcpy", env={}, seconds=seconds)


@pytest.mark.anyio
@pytest.mark.parametrize("exit_code", [0, 1, 2])
async def test_watched_launch_reports_an_early_exit_at_once(fake_executable, spawned, exit_code):
    started = time.monotonic()
    assert await watch(fake_executable(exit_code=exit_code), seconds=30) == exit_code
    assert time.monotonic() - started < 10
    # The process was waited for, so it can't stay a zombie on POSIX.
    [(_args, _kwargs, process)] = spawned
    assert process.returncode == exit_code


@pytest.mark.anyio
async def test_watched_launch_leaves_a_running_process_alone(fake_executable, spawned):
    assert await watch(fake_executable(sleep=True, exit_code=3), seconds=0.2) is None
    [(_args, _kwargs, process)] = spawned
    assert process.returncode is None
    await wait_for_exit(process, 3)


@pytest.mark.anyio
async def test_cancelled_watch_leaves_the_process_running(fake_executable, spawned):
    watching = asyncio.create_task(watch(fake_executable(sleep=True, exit_code=3), seconds=30))
    while not spawned:
        await asyncio.sleep(0.01)
    watching.cancel()
    with pytest.raises(asyncio.CancelledError):
        await watching
    [(_args, _kwargs, process)] = spawned
    assert process.returncode is None
    await wait_for_exit(process, 3)


async def wait_for_exit(process, exit_code):
    """Wait until the sidecar's own thread has collected the exit code."""
    async with asyncio.timeout(10):
        while process.returncode is None:
            await asyncio.sleep(0.05)
    assert process.returncode == exit_code


@pytest.mark.anyio
async def test_watched_launch_hides_console_and_output(fake_executable, spawned):
    await watch(fake_executable(), seconds=30)
    [(_args, kwargs, _process)] = spawned
    assert kwargs["stdin"] == kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
    expected_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert kwargs["creationflags"] == expected_flags


@pytest.mark.anyio
async def test_watched_launch_of_an_unstartable_binary_is_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="^scrcpy unavailable: binary could not"):
        await watch(tmp_path / "missing.exe", seconds=30)


# Launch, and owned processes


def launch(path, on_exit=None, args=()):
    return ProcessRunner().launch(path, args, tool="scrcpy", env={}, on_exit=on_exit)


@pytest.mark.anyio
async def test_launch_reports_when_the_process_ends(fake_executable, spawned):
    exit_codes = queue.SimpleQueue()
    await launch(fake_executable(sleep=True, exit_code=3), exit_codes.put)
    assert exit_codes.empty()
    assert await asyncio.to_thread(exit_codes.get, timeout=10) == 3


@pytest.mark.anyio
async def test_launch_reports_no_end_of_a_process_that_never_started(tmp_path):
    exit_codes = queue.SimpleQueue()
    with pytest.raises(ToolUnavailableError):
        await launch(tmp_path / "missing.exe", exit_codes.put)
    assert exit_codes.empty()


def launch_owned(path, args=(), on_exit=None):
    return ProcessRunner().launch_owned(path, args, tool="scrcpy", env={}, on_exit=on_exit)


@pytest.mark.anyio
async def test_an_owned_process_can_be_stopped(spawned):
    owned = await launch_owned(PYTHON, ["-c", "import time; time.sleep(30)"])
    assert owned.is_running()
    assert owned.exit_code() is None
    owned.stop()
    [(_args, _kwargs, process)] = spawned
    process.wait(timeout=10)
    assert not owned.is_running()
    owned.stop()  # Harmless once it has ended.


@pytest.mark.anyio
async def test_an_owned_process_can_end_by_itself(fake_executable):
    exit_codes = queue.SimpleQueue()
    owned = await launch_owned(fake_executable(exit_code=2), on_exit=exit_codes.put)
    assert exit_codes.get(timeout=10) == 2
    assert not owned.is_running()
    assert owned.exit_code() == 2


@pytest.mark.anyio
async def test_an_owned_process_that_cannot_start_is_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="^scrcpy unavailable: binary could not"):
        await launch_owned(tmp_path / "missing.exe")


@pytest.mark.anyio
async def test_owned_processes_run_without_their_job(spawned, monkeypatch, caplog):
    """The sound is worth more than the guarantee that it ends after a crash."""

    def fail(_process):
        raise OSError("no job")

    monkeypatch.setattr(process_runner, "end_with_sidecar", fail)
    owned = await launch_owned(PYTHON, ["-c", "import time; time.sleep(30)"])
    assert owned.is_running()
    assert "no job" in caplog.text
    owned.stop()


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has job objects")
def test_only_owned_processes_end_with_a_killed_sidecar(tmp_path):
    # The python.exe of a virtual environment is a launcher, which would add a process.
    python = getattr(sys, "_base_executable", sys.executable)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    sidecar = subprocess.Popen([python, str(OWNING_SIDECAR), str(tmp_path)], env=env)
    try:
        running = {name: _open_process(tmp_path / name) for name in ("owned", "child", "window")}
        sidecar.kill()
        assert _has_ended(running["owned"], seconds=10)
        # An adb server that the owned process started must go on, like the windows.
        assert not _has_ended(running["child"], seconds=0.5)
        assert not _has_ended(running["window"], seconds=0)
    finally:
        sidecar.kill()
        for name in ("owned", "child", "window"):
            with contextlib.suppress(OSError, ValueError):
                os.kill(int((tmp_path / name).read_text()), signal.SIGTERM)


def _open_process(pid_file: Path) -> int:
    """Wait for the file that the process writes, and return a handle of the process."""
    deadline = time.monotonic() + 15
    while not (pid_file.exists() and pid_file.read_text().endswith("\n")):
        assert time.monotonic() < deadline, f"{pid_file.name} did not start"
        time.sleep(0.02)
    synchronize = 0x00100000
    handle = _kernel32().OpenProcess(synchronize, False, int(pid_file.read_text()))
    assert handle
    return handle


def _has_ended(handle: int, *, seconds: float) -> bool:
    return _kernel32().WaitForSingleObject(handle, int(seconds * 1000)) == 0


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    return kernel32
