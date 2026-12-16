import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from descpy_api.config import Settings, get_settings
from descpy_api.main import app

IS_WINDOWS = sys.platform == "win32"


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
def use_manifest(tmp_path, use_settings):
    """Point the app at a tools.json with the given raw content or scrcpy binary path."""

    def apply(*, binary=None, content=None):
        manifest = tmp_path / "tools.json"
        if content is None:
            content = json.dumps({"scrcpy": {"path": str(binary)}})
        manifest.write_text(content)
        use_settings(Settings(tools_manifest=manifest))

    return apply


@pytest.fixture
def fake_executable(tmp_path):
    """Build a real, device-free executable for subprocess and HTTP tests."""
    counter = 0

    def make(output="scrcpy 5.0", exit_code=0, sleep=False):
        nonlocal counter
        counter += 1
        path = tmp_path / f"fake-{counter}{'.cmd' if IS_WINDOWS else ''}"
        if IS_WINDOWS:
            lines = ["@echo off"]
            if sleep:
                lines.append("ping -n 3 127.0.0.1 >nul")
            lines.extend(f"echo({line}" for line in output.splitlines())
            lines.append(f"exit /b {exit_code}")
        else:
            lines = ["#!/bin/sh"]
            if sleep:
                lines.append("sleep 2")
            lines.extend(
                "printf '%s\\n' '" + line.replace("'", "'\"'\"'") + "'"
                for line in output.splitlines()
            )
            lines.append(f"exit {exit_code}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        path.chmod(0o755)
        return path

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
