import asyncio
import ctypes
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from descpy_api.api.shutdown import end_on_shutdown, end_streams_on_shutdown
from descpy_api.infrastructure.adb.adapter import ANDROID_VERSION_COMMAND
from descpy_api.infrastructure.adb.media_session import SESSIONS_COMMAND
from descpy_api.infrastructure.adb.recordings import RECORDINGS_COMMAND

SERVE_APP = Path(__file__).with_name("serve_app.py")
READY_LINE = "1A2B3C4D       device product:shiba model:Pixel_8 device:shiba transport_id:1"
HEARD = "riid 7; active? true\nrec update riid:7 uid:2000 session:1 src:REMOTE_SUBMIX"
STARTUP_SECONDS = 20
STOP_SECONDS = 5
# On one Windows PC, up to 1 in 100 closes between two sockets on 127.0.0.1 never reached
# the other side, so the sidecar did not see the client leave. On ::1 none were lost.
SERVER_HOST = "::1"
# `reject_web_pages` accepts only the host names 127.0.0.1 and localhost.
CLIENT_HEADERS = {"Host": "127.0.0.1"}


# The lifespan


@pytest.fixture
def restore_sigint():
    original = signal.getsignal(signal.SIGINT)
    yield
    signal.signal(signal.SIGINT, original)


@pytest.mark.anyio
async def test_signal_ends_open_streams_first(restore_sigint):
    calls = []
    signal.signal(signal.SIGINT, lambda sig, _frame: calls.append(("server", sig)))
    async with end_streams_on_shutdown(None):
        with end_on_shutdown(lambda: calls.append("stream")):
            signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
            await asyncio.sleep(0)
    assert calls == [("server", signal.SIGINT), "stream"]


@pytest.mark.anyio
async def test_closed_streams_are_not_ended(restore_sigint):
    calls = []
    signal.signal(signal.SIGINT, lambda _sig, _frame: None)
    async with end_streams_on_shutdown(None):
        with end_on_shutdown(lambda: calls.append("stream")):
            pass
        signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
        await asyncio.sleep(0)
    assert calls == []


@pytest.mark.anyio
async def test_lifespan_restores_the_handlers(restore_sigint):
    def handler(_sig, _frame):
        pass

    signal.signal(signal.SIGINT, handler)
    async with end_streams_on_shutdown(None):
        assert signal.getsignal(signal.SIGINT) is not handler
    assert signal.getsignal(signal.SIGINT) is handler


@pytest.mark.anyio
async def test_default_handlers_are_left_alone(restore_sigint):
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    async with end_streams_on_shutdown(None):
        assert signal.getsignal(signal.SIGINT) is signal.SIG_DFL


@pytest.mark.anyio
async def test_lifespan_does_nothing_outside_the_main_thread(restore_sigint):
    def handler(_sig, _frame):
        pass

    signal.signal(signal.SIGINT, handler)

    async def enter():
        async with end_streams_on_shutdown(None):
            return signal.getsignal(signal.SIGINT)

    assert await asyncio.to_thread(asyncio.run, enter()) is handler


# A real server


def is_running(pid):
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True
    from ctypes import wintypes

    synchronize, wait_timeout = 0x00100000, 0x102
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(synchronize, False, pid)
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, 0) == wait_timeout
    finally:
        kernel32.CloseHandle(handle)


def wait_until(condition, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def free_port():
    with socket.socket(socket.AF_INET6) as probe:
        probe.bind((SERVER_HOST, 0))
        return probe.getsockname()[1]


class Server:
    def __init__(self, process, url, port, folder):
        self.process = process
        self.url = url
        self.port = port
        self.folder = folder

    def stop(self):
        (self.folder / "stop").touch()

    def fail_socket_shutdown(self):
        (self.folder / "fail_socket_shutdown").touch()


# Writes the PID of the fake scrcpy: on Windows a script that runs this, elsewhere itself.
WRITE_SCRCPY_PID = (
    "import os, sys, time; from pathlib import Path; "
    "pid = os.getppid() if sys.platform == 'win32' else os.getpid(); "
    "Path(sys.argv[1]).write_text(f'{pid}.'); time.sleep(20)"
)


def fake_scrcpy_command(pid_file):
    # The python.exe of a virtual environment is a launcher, which would add a process.
    python = getattr(sys, "_base_executable", sys.executable)
    return [python, "-c", WRITE_SCRCPY_PID, str(pid_file)]


@pytest.fixture
def server(tmp_path, fake_adb, fake_tracker, fake_executable):
    """Run the sidecar with a fake adb that follows devices, and stop it at teardown."""
    tracker = fake_tracker()
    tracker.send(READY_LINE)
    manifest = tmp_path / "tools.json"
    sound_args = "--no-control --no-video --no-window --require-audio --serial=1A2B3C4D"
    scrcpy = fake_executable(
        run=fake_scrcpy_command(tmp_path / "window"),
        replies={sound_args: {"run": fake_scrcpy_command(tmp_path / "sound")}},
    )
    tools = {"adb": fake_adb(tracker=tracker), "scrcpy": scrcpy}
    manifest.write_text(json.dumps({name: {"path": str(path)} for name, path in tools.items()}))
    port = free_port()
    log = (tmp_path / "server.log").open("wb")
    process = subprocess.Popen(
        [sys.executable, str(SERVE_APP), SERVER_HOST, str(port), str(tmp_path)],
        env={**os.environ, "DESCPY_TOOLS_MANIFEST": str(manifest)},
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    url = f"http://[{SERVER_HOST}]:{port}"

    def answers():
        try:
            return httpx.get(f"{url}/openapi.json", timeout=1).status_code == 200
        except httpx.TransportError:
            return False

    try:
        assert wait_until(answers, STARTUP_SECONDS), "the sidecar did not start"
        yield Server(process, url, port, tmp_path), tracker
    finally:
        process.kill()
        process.wait()
        log.close()


def open_events(server):
    url = f"{server.url}/devices/events"
    return httpx.stream("GET", url, headers=CLIENT_HEADERS, timeout=10)


def first_event(lines):
    return json.loads(next(line for line in lines if line.startswith("data: "))[6:])


def test_leaving_the_stream_closes_its_connection(server, adb_server):
    server, tracker = server
    # The second time shows that adb's server still runs.
    for _ in range(2):
        with open_events(server) as response:
            # Dropping the line iterator would close the connection.
            lines = response.iter_lines()
            assert first_event(lines)["devices"][0]["serial"] == "1A2B3C4D"
            time.sleep(0.5)
            assert tracker.followers == 1
        assert wait_until(lambda: tracker.followers == 0, STOP_SECONDS)
    assert "host:kill" not in adb_server.requests


def test_server_stops_with_a_stream_open(server):
    server, tracker = server
    with open_events(server) as response:
        lines = response.iter_lines()
        first_event(lines)
        server.stop()
        start = time.monotonic()
        # Only the blank line that ends the first event is left. On Windows the
        # connection is sometimes reset as the server process exits; without the
        # fix, reading waits for the timeout instead.
        try:
            assert list(lines) == [""]
        except httpx.ReadError:
            pass
    server.process.wait(timeout=STOP_SECONDS * 3)
    assert time.monotonic() - start < STOP_SECONDS
    assert wait_until(lambda: tracker.followers == 0, STOP_SECONDS)


def test_stopping_ends_the_sound_and_leaves_the_window(server):
    server, _ = server
    url, body = f"{server.url}/mirror/run", {"serial": "1A2B3C4D"}
    assert httpx.post(url, headers=CLIENT_HEADERS, json=body, timeout=10).status_code == 202
    window, sound = (server.folder / name for name in ("window", "sound"))

    def is_written(file):
        return file.exists() and file.read_text().endswith(".")

    assert wait_until(lambda: is_written(window) and is_written(sound), STARTUP_SECONDS)
    window_pid, sound_pid = (int(file.read_text().rstrip(".")) for file in (window, sound))
    try:
        assert is_running(sound_pid)
        server.stop()
        assert wait_until(lambda: not is_running(sound_pid), STOP_SECONDS)
        assert is_running(window_pid)
    finally:
        os.kill(window_pid, signal.SIGTERM)


def test_streams_the_sound_until_the_server_stops(server, adb_server):
    """Start, what plays, and the end of the stream and the sound, through real HTTP."""
    server, _ = server
    adb_server.shells["1A2B3C4D", ANDROID_VERSION_COMMAND] = {"output": "34\n14"}
    adb_server.shells["1A2B3C4D", RECORDINGS_COMMAND] = {"output": HEARD}
    adb_server.shells["1A2B3C4D", SESSIONS_COMMAND] = {"output": "Media button session is null"}
    off = {"state": "off", "reason": None, "window_plays": False, "now_playing": None}
    url = f"{server.url}/devices/1A2B3C4D/audio/events"
    with httpx.stream("GET", url, headers=CLIENT_HEADERS, timeout=10) as response:
        lines = response.iter_lines()
        assert first_event(lines) == off
        start_url, body = f"{server.url}/audio/start", {"serial": "1A2B3C4D"}
        answer = httpx.post(start_url, headers=CLIENT_HEADERS, json=body, timeout=10)
        assert answer.status_code == 202
        assert first_event(lines) == {**off, "state": "connecting"}
        assert first_event(lines) == {**off, "state": "playing"}
        assert wait_until(lambda: ("1A2B3C4D", SESSIONS_COMMAND) in adb_server.shell_calls, 5)
        server.stop()
        server.process.wait(timeout=STOP_SECONDS * 3)
    sound = server.folder / "sound"
    if sound.exists() and sound.read_text().endswith("."):
        pid = int(sound.read_text().rstrip("."))
        assert wait_until(lambda: not is_running(pid), STOP_SECONDS)


def connect(server):
    """Return a connection that the server answered on, so that it knows about it."""
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        connection = socket.socket(socket.AF_INET6)
        connection.settimeout(1)
        try:
            connection.connect((SERVER_HOST, server.port))
            connection.sendall(b"GET /openapi.json HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            if connection.recv(4096).startswith(b"HTTP/1.1 200"):
                return connection
        except OSError:
            pass
        connection.close()
    raise AssertionError("the sidecar did not answer")


def reset(connection):
    """Close a connection with a reset, as when a client crashes."""
    linger_on, no_seconds = 1, 0
    # Windows declares the two fields of `struct linger` as shorts, other systems as ints.
    linger = struct.pack("hh" if sys.platform == "win32" else "ii", linger_on, no_seconds)
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
    connection.close()


def test_server_stops_after_a_client_reset_its_connection(server):
    server, _ = server
    connection = connect(server)
    server.fail_socket_shutdown()
    reset(connection)
    server.stop()
    server.process.wait(timeout=STOP_SECONDS)
