import subprocess
import sys

import pytest

from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.tools.scrcpy import get_scrcpy_version, parse_version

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
        (REAL_SCRCPY_5_OUTPUT, "5.0"),
        ("\n \n scrcpy 5.0\n", "5.0"),
        ("scrcpy 3.3.4", "3.3.4"),
        ("scrcpy 5.0-rc1", "5.0-rc1"),
    ],
)
def test_parse_version(output, expected):
    assert parse_version(output) == expected


@pytest.mark.parametrize("output", ["", "\n", "hello", "hello\nscrcpy 5.0", "scrcpy"])
def test_parse_invalid_version(output):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        parse_version(output)


@pytest.mark.anyio
async def test_run_success(fake_executable):
    path = fake_executable("scrcpy 5.0\ndependencies")
    result = await get_scrcpy_version(path)
    assert result.version == "5.0"
    assert result.path == path.resolve()


@pytest.mark.anyio
async def test_run_failure(fake_executable):
    with pytest.raises(ToolExecutionError, match="exit status 7"):
        await get_scrcpy_version(fake_executable("private output", exit_code=7))


@pytest.mark.anyio
async def test_run_timeout(fake_executable, monkeypatch):
    processes = []
    create = subprocess.Popen

    def track(*args, **kwargs):
        assert args[0][1] == "--version"
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["stderr"] == subprocess.STDOUT
        assert kwargs["creationflags"] == (
            subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        process = create(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(subprocess, "Popen", track)
    with pytest.raises(ToolExecutionError, match="timed out"):
        await get_scrcpy_version(fake_executable(sleep=True), timeout=0.05)
    assert len(processes) == 1
    assert processes[0].poll() is not None


@pytest.mark.anyio
async def test_run_missing(tmp_path):
    with pytest.raises(ToolUnavailableError, match="unavailable"):
        await get_scrcpy_version(tmp_path / "missing.exe")


@pytest.mark.anyio
async def test_run_invalid_output(fake_executable):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        await get_scrcpy_version(fake_executable("hello"))
