import asyncio
import subprocess
import sys
import time
from pathlib import Path

import pytest

from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.core.process_runner import ProcessRunner

PYTHON = Path(sys.executable)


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
