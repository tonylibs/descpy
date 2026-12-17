import json
import shlex
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from descpy_api.config import Settings, get_settings
from descpy_api.main import app

IS_WINDOWS = sys.platform == "win32"
ADB_VERSION_OUTPUT = "Android Debug Bridge version 1.0.41\nVersion 37.0.1-15733141"


@pytest.fixture
def anyio_backend():
    return "asyncio"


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


def _script_reply(output="", exit_code=0, sleep=False):
    """Return the script lines that print `output` and exit."""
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
        jumps = [f'if "%*"=="{args}" goto reply{i}' for i, args in enumerate(replies)]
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
    for exactly those arguments; every other call gets the default ones.
    """
    counter = 0

    def make(output="scrcpy 5.0", exit_code=0, sleep=False, replies=None):
        nonlocal counter
        counter += 1
        path = tmp_path / f"fake-{counter}{'.cmd' if IS_WINDOWS else ''}"
        default = {"output": output, "exit_code": exit_code, "sleep": sleep}
        path.write_text("\n".join(_script(default, replies or {})) + "\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    return make


@pytest.fixture
def fake_adb(fake_executable):
    """Build a fake adb that lists the given `adb devices -l` lines.

    `names` maps a serial to the reply to its name lookup; other lookups fail.
    """

    def make(*lines, names=None, devices=None, version=None):
        lookups = {
            f"-s {serial} shell settings get global device_name": reply
            for serial, reply in (names or {}).items()
        }
        return fake_executable(
            "unexpected call",
            exit_code=1,
            replies={
                "version": version or {"output": ADB_VERSION_OUTPUT},
                "devices -l": devices
                or {"output": "\n".join(["List of devices attached", *lines, ""])},
                **lookups,
            },
        )

    return make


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
