import json
import shlex
import subprocess
import sys

import pytest
from fake_adb_server import HOST, FakeAdbServer, FakeTracker
from fastapi.testclient import TestClient

from descpy_api.api import deps
from descpy_api.api.deps import get_known_apps
from descpy_api.config import Settings, get_settings
from descpy_api.infrastructure.adb.adapter import ANDROID_VERSION_COMMAND, NAME_COMMAND
from descpy_api.infrastructure.scrcpy import start_queue
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.main import app

IS_WINDOWS = sys.platform == "win32"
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
def adb_server(request, monkeypatch):
    """Keep every test away from the user's adb server, except those for the real one."""
    if request.node.get_closest_marker("integration"):
        yield None
        return
    server = FakeAdbServer()
    monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", str(server.port))
    monkeypatch.setattr("descpy_api.infrastructure.adb.server.HOST", HOST)
    yield server
    server.close()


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
def fake_adb(fake_executable, adb_server):
    """Build a fake adb whose server lists the given devices, as `adb devices -l` writes them.

    `names` and `androids` map a serial to the reply to its name and Android version
    lookup; other lookups fail. `start` is the reply to `start-server`, which does nothing
    without it, as when the server runs.
    """

    def make(
        *lines, names=None, androids=None, devices=None, version=None, tracker=None, start=None
    ):
        adb_server.devices = devices or {"lines": lines}
        adb_server.tracker = tracker
        for command, replies in ((NAME_COMMAND, names), (ANDROID_VERSION_COMMAND, androids)):
            for serial, reply in (replies or {}).items():
                adb_server.shells[serial, command] = reply
        return fake_executable(
            "unexpected call",
            exit_code=1,
            replies={
                "version": version or {"output": ADB_VERSION_OUTPUT},
                "start-server": start or {},
            },
        )

    return make


@pytest.fixture
def fake_tracker():
    """Make device trackers for `fake_adb`."""
    return FakeTracker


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


@pytest.fixture
def steps(adb_server, spawned):
    """Return a function that lists what was done so far, in order.

    A step is the arguments of a program that was started, or the serial and the command that
    adb's server got for a phone.
    """
    asked = []
    adb_server.on_shell = lambda *call: asked.append((len(spawned), call))

    def list_steps() -> list:
        programs = [(i + 0.5, args[0][1:]) for i, (args, _kwargs, _process) in enumerate(spawned)]
        return [step for _position, step in sorted([*asked, *programs], key=lambda s: s[0])]

    return list_steps
