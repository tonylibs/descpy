import asyncio
import subprocess
import sys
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
