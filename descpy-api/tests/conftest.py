import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from descpy_api.api import deps
from descpy_api.api.deps import get_known_apps
from descpy_api.config import Settings, get_settings
from descpy_api.infrastructure.scrcpy import start_queue
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.main import app

IS_WINDOWS = sys.platform == "win32"
FAKE_TRACKER = Path(__file__).with_name("fake_tracker.py")
ANDROID_VERSION_COMMAND = "getprop ro.build.version.sdk ; getprop ro.build.version.release"
ADB_VERSION_OUTPUT = "Android Debug Bridge version 1.0.41\nVersion 37.0.1-15733141"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """Keep every test, and every process it starts, away from the user's real data."""
    folder = tmp_path / "app-data"
    monkeypatch.setenv("DESCPY_DATA_DIR", str(folder))
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def forget_known_apps():
    """Keep the apps that one test listed from the others."""
    get_known_apps.cache_clear()


@pytest.fixture(autouse=True)
def start_at_once(monkeypatch):
    """Fake executables share no file, so they don't have to wait for each other."""
    monkeypatch.setattr(deps, "_start_queue", start_queue.StartQueue())
    monkeypatch.setattr(start_queue, "LONGEST_START_SECONDS", 0)


@pytest.fixture(autouse=True)
def phone_sound(monkeypatch):
    """Give each test its own count of windows, and stop what still plays."""
    sound = PhoneSound()
    monkeypatch.setattr(deps, "_phone_sound", sound)
    yield sound
    sound.stop_all()


@pytest.fixture
def client():
    with TestClient(app, base_url="http://127.0.0.1:8000") as test_client:
        yield test_client


@pytest.fixture
def use_settings():
    """Override the app's Settings dependency for one test."""

    def apply(settings: Settings) -> None:
        app.dependency_overrides[get_settings] = lambda: settings

    yield apply
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def use_manifest(tmp_path, use_settings, fake_adb):
    """Point the app at a tools.json with the given raw content or binary paths.

    `binary` is scrcpy. Without `adb`, the manifest names a working adb with no devices.
    """

    def apply(*, binary=None, adb=None, content=None):
        manifest = tmp_path / "tools.json"
        if content is None:
            paths = {"scrcpy": binary, "adb": adb or fake_adb()}
            content = json.dumps({name: {"path": str(path)} for name, path in paths.items()})
        manifest.write_text(content)
        use_settings(Settings(tools_manifest=manifest))

    return apply


def _script_reply(output="", exit_code=0, sleep=False, run=None):
    """Return the script lines that print `output` and exit, or that run `run` instead."""
    if run is not None:
        if IS_WINDOWS:
            return [subprocess.list2cmdline(run), "exit /b %errorlevel%"]
        return [shlex.join(["exec", *run])]
    if IS_WINDOWS:
        wait = ["ping -n 3 127.0.0.1 >nul"] if sleep else []
        echo = [f"echo({line}" for line in output.splitlines()]
        return [*wait, *echo, f"exit /b {exit_code}"]
    wait = ["sleep 2"] if sleep else []
    echo = [f"printf '%s\\n' {shlex.quote(line)}" for line in output.splitlines()]
    return [*wait, *echo, f"exit {exit_code}"]


def _script(default, replies):
    """Return a script that picks its reply by the exact, space-joined arguments."""
    if IS_WINDOWS:
        # An argument with a space arrives in quotes, which `if` can't compare.
        jumps = [
            'set "args=%*"',
            'if defined args set "args=%args:"=%"',
            *(f'if "%args%"=="{args}" goto reply{i}' for i, args in enumerate(replies)),
        ]
        bodies = [
            line
            for i, reply in enumerate(replies.values())
            for line in (f":reply{i}", *_script_reply(**reply))
        ]
        return ["@echo off", *jumps, *_script_reply(**default), *bodies]
    cases = [
        line
        for args, reply in replies.items()
        for line in (f'if [ "$*" = {shlex.quote(args)} ]; then', *_script_reply(**reply), "fi")
    ]
    return ["#!/bin/sh", *cases, *_script_reply(**default)]


@pytest.fixture
def fake_executable(tmp_path):
    """Build a real, device-free executable for subprocess and HTTP tests.

    `replies` maps space-joined arguments to the `output`, `exit_code` and `sleep` used
    for exactly those arguments, or to a command to `run`; every other call gets the
    default ones, or runs the default `run`.
    """
    counter = 0

    def make(output="scrcpy 5.0", exit_code=0, sleep=False, replies=None, run=None):
        nonlocal counter
        counter += 1
        path = tmp_path / f"fake-{counter}{'.cmd' if IS_WINDOWS else ''}"
        default = {"output": output, "exit_code": exit_code, "sleep": sleep, "run": run}
        path.write_text("\n".join(_script(default, replies or {})) + "\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    return make


@pytest.fixture
def fake_adb(fake_executable):
    """Build a fake adb that lists the given `adb devices -l` lines.

    `names` and `androids` map a serial to the reply to its name and Android version
    lookup; other lookups fail.
    """

    def make(*lines, names=None, androids=None, devices=None, version=None, tracker=None):
        lookups = {
            f"-s {serial} shell settings get global device_name": reply
            for serial, reply in (names or {}).items()
        } | {
            f"-s {serial} shell {ANDROID_VERSION_COMMAND}": reply
            for serial, reply in (androids or {}).items()
        }
        return fake_executable(
            "unexpected call",
            exit_code=1,
            replies={
                "version": version or {"output": ADB_VERSION_OUTPUT},
                "devices -l": devices
                or {"output": "\n".join(["List of devices attached", *lines, ""])},
                **lookups,
                **({"track-devices -l": {"run": tracker.command}} if tracker else {}),
            },
        )

    return make


class FakeTracker:
    """Controls what a fake `adb track-devices -l` writes, through files in a folder."""

    def __init__(self, folder: Path):
        self.folder = folder
        # A venv's python.exe on Windows starts the real one as its child, so the
        # script's parent would be that launcher instead of the process descpy starts.
        python = getattr(sys, "_base_executable", sys.executable)
        self.command = [python, str(FAKE_TRACKER), str(folder)]
        self._sent = 0

    def send(self, *lines: str, newline: str = "\n") -> None:
        """Write one device list as adb frames it; the length counts `\n` line ends."""
        payload = "".join(f"{line}\n" for line in lines).encode()
        message = f"{len(payload):04x}".encode() + payload.replace(b"\n", newline.encode())
        self.send_raw(message)

    def send_raw(self, data: bytes) -> None:
        temporary = self.folder / "next.tmp"
        temporary.write_bytes(data)
        # The script must never see half a file.
        os.replace(temporary, self.folder / f"{self._sent}.msg")
        self._sent += 1

    def end(self, exit_code: int = 0) -> None:
        """Stop the script once it has written everything that was sent."""
        (self.folder / "end").write_text(str(exit_code))

    @property
    def pid(self) -> int | None:
        """The process descpy started for it, once it runs."""
        path = self.folder / "pid"
        return int(path.read_text()) if path.exists() else None


@pytest.fixture
def fake_tracker(tmp_path):
    """Make fake device trackers, and stop all of them at teardown."""
    trackers = []

    def make():
        folder = tmp_path / f"tracker-{len(trackers)}"
        folder.mkdir()
        trackers.append(FakeTracker(folder))
        return trackers[-1]

    yield make
    for tracker in trackers:
        tracker.end()


@pytest.fixture
def spawned(monkeypatch):
    """Record every Popen call, spawn the real process, and wait for it at teardown."""
    calls = []
    create = subprocess.Popen

    def track(*args, **kwargs):
        process = create(*args, **kwargs)
        calls.append((args, kwargs, process))
        return process

    monkeypatch.setattr(subprocess, "Popen", track)
    yield calls
    for _args, _kwargs, process in calls:
        process.wait(timeout=10)
