"""A tool that is a batch file runs in cmd.exe, which reads the arguments as commands again."""

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

from descpy_api.domain.errors import ToolUnavailableError
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import WAIT_FOR_SERVER

SERVER_FILE = "/data/local/tmp/scrcpy-server.jar"
PRINT_ARGS = "import json, sys; print(json.dumps(sys.argv[1:]))"
windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="only Windows runs batch files with cmd.exe"
)

STARTS = {
    "run": lambda path, args: ProcessRunner().run(
        path, args, tool="adb", command="devices", timeout=10
    ),
    "launch": lambda path, args: ProcessRunner().launch(path, args, tool="adb", env={}),
    "launch_owned": lambda path, args: ProcessRunner().launch_owned(path, args, tool="adb", env={}),
    "launch_watched": lambda path, args: ProcessRunner().launch_watched(
        path, args, tool="adb", env={}, seconds=10
    ),
    "stream": lambda path, args: ProcessRunner().stream(
        path, args, tool="adb", decode=lambda chunk: [chunk]
    ),
}


@pytest.fixture
def batch_file(tmp_path):
    """A wrapper that keeps its arguments in a variable, as many do, and prints them."""
    script = tmp_path / "print_args.py"
    script.write_text(PRINT_ARGS, encoding="utf-8")
    path = tmp_path / "adb.cmd"
    path.write_text(f'@echo off\nset "args=%*"\n"{sys.executable}" "{script}" %*\n')
    return path


@windows_only
@pytest.mark.parametrize("start", STARTS.values(), ids=STARTS)
@pytest.mark.parametrize(
    "serial",
    ["x&echo.>{marker}", "x &echo.>{marker}&", 'x"&echo.>{marker}&rem ', "x>{marker}"],
    ids=["plain", "with a space", "with a quote", "redirect"],
)
def test_no_start_lets_an_argument_run_a_command(tmp_path, batch_file, spawned, start, serial):
    marker = tmp_path / "marker"
    error = None
    try:
        asyncio.run(start(batch_file, ["-s", serial.format(marker=marker), "shell"]))
    except ToolUnavailableError as exc:
        error = str(exc)
    for _args, _kwargs, process in spawned:
        process.wait(timeout=10)
    assert not marker.exists()
    assert error == "adb unavailable: a batch file can't take this argument safely"
    assert spawned == []


@windows_only
@pytest.mark.parametrize(
    ("method", "url", "fields"),
    [
        ("POST", "/mirror/run", {}),
        ("POST", "/dex/run", {}),
        ("POST", "/camera/run", {}),
        ("POST", "/apps/run", {"package": "com.android.chrome"}),
        ("GET", "/devices/{serial}/displays", None),
        ("GET", "/devices/{serial}/apps", None),
    ],
)
def test_a_serial_from_a_client_runs_no_command(
    client, use_manifest, fake_adb, fake_executable, spawned, tmp_path, method, url, fields
):
    marker = tmp_path / "marker"
    serial = f"x&echo.>{marker}"
    # Camera asks for the Android version first.
    adb = fake_adb(androids={serial: {"output": "31\n12"}})
    use_manifest(binary=fake_executable(), adb=adb)
    body = None if fields is None else {"serial": serial, **fields}
    response = client.request(method, url.format(serial=quote(serial, safe="")), json=body)
    for _args, _kwargs, process in spawned:
        process.wait(timeout=10)
    assert not marker.exists()
    assert response.status_code == 503
    assert response.json()["detail"].endswith("a batch file can't take this argument safely")


@pytest.mark.parametrize("character", list('"%!^&|<>\r\n'))
@pytest.mark.parametrize("name", ["adb.cmd", "adb.BAT"])
def test_refuses_what_cmd_would_change_or_run(tmp_path, spawned, name, character):
    with pytest.raises(ToolUnavailableError) as error:
        asyncio.run(STARTS["run"](tmp_path / name, ["-s", f"x{character}y"]))
    assert str(error.value) == "adb unavailable: a batch file can't take this argument safely"
    assert spawned == []


@windows_only
@pytest.mark.parametrize(
    "serial",
    ["1A2B3C4D", "192.168.1.2:5555", "[fe80::1]:5555", "adb-X (2)._adb-tls-connect._tcp"],
)
def test_a_batch_file_gets_a_valid_serial_unchanged(batch_file, serial):
    args = ["-s", serial, "shell", WAIT_FOR_SERVER]
    assert json.loads(asyncio.run(STARTS["run"](batch_file, args))) == args


def test_a_program_gets_every_argument_unchanged():
    args = ["x&y", 'a "b" c', "%OS%", "x^y|z<>!", "line\nbreak"]
    output = asyncio.run(STARTS["run"](Path(sys.executable), ["-c", PRINT_ARGS, *args]))
    assert json.loads(output) == args


@pytest.mark.skipif(shutil.which("sh") is None, reason="needs a POSIX shell")
@pytest.mark.parametrize(
    ("sleep", "looks"),
    [("echo look", 50), ('echo look; rm -f "$file"', 1)],
    ids=["file stays", "file goes"],
)
def test_the_wait_for_the_server_ends(tmp_path, sleep, looks):
    (tmp_path / "server.jar").touch()
    script = WAIT_FOR_SERVER.replace(SERVER_FILE, '"$file"')
    assert script != WAIT_FOR_SERVER
    result = subprocess.run(
        ["sh", "-c", f"file=server.jar; sleep() {{ {sleep}; }}; {script}"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.stdout.split() == ["look"] * looks
