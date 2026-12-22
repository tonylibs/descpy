import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
import uvicorn

from descpy_api import entrypoint


def test_parse_args_defaults():
    args = entrypoint.parse_args([])
    assert args.host == "127.0.0.1"
    assert args.port == 8000


def test_parse_args_custom_host_and_port():
    args = entrypoint.parse_args(["--host", "127.0.0.1", "--port", "9123"])
    assert args.host == "127.0.0.1"
    assert args.port == 9123


def test_parse_args_rejects_non_integer_port():
    with pytest.raises(SystemExit):
        entrypoint.parse_args(["--port", "not-a-port"])


def test_frozen_discovers_sibling_tools_manifest(monkeypatch, tmp_path):
    exe = tmp_path / "sidecar" / "descpy-api.exe"
    manifest = tmp_path / "tools" / "tools.json"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"scrcpy": {"path": "scrcpy/scrcpy.exe"}}', encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)

    discovered = entrypoint.configure_frozen_tools_manifest()
    assert discovered == manifest.resolve()
    assert Path(entrypoint.os.environ["DESCPY_TOOLS_MANIFEST"]) == manifest.resolve()


def test_frozen_treats_empty_manifest_env_as_unset(monkeypatch, tmp_path):
    exe = tmp_path / "sidecar" / "descpy-api.exe"
    manifest = tmp_path / "tools" / "tools.json"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    manifest.parent.mkdir(parents=True)
    manifest.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setenv("DESCPY_TOOLS_MANIFEST", "")

    discovered = entrypoint.configure_frozen_tools_manifest()
    assert discovered == manifest.resolve()
    assert Path(entrypoint.os.environ["DESCPY_TOOLS_MANIFEST"]) == manifest.resolve()


def test_frozen_explicit_manifest_takes_precedence(monkeypatch, tmp_path):
    exe = tmp_path / "sidecar" / "descpy-api.exe"
    bundled = tmp_path / "tools" / "tools.json"
    explicit = tmp_path / "custom" / "tools.json"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    bundled.parent.mkdir(parents=True)
    bundled.write_text("{}", encoding="utf-8")
    explicit.parent.mkdir(parents=True)
    explicit.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setenv("DESCPY_TOOLS_MANIFEST", str(explicit))

    assert entrypoint.configure_frozen_tools_manifest() is None
    assert entrypoint.os.environ["DESCPY_TOOLS_MANIFEST"] == str(explicit)


def test_frozen_without_bundled_manifest_leaves_env_unset(monkeypatch, tmp_path):
    exe = tmp_path / "sidecar" / "descpy-api.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)

    assert entrypoint.configure_frozen_tools_manifest() is None
    assert "DESCPY_TOOLS_MANIFEST" not in entrypoint.os.environ


def test_unfrozen_preserves_path_fallback(monkeypatch, tmp_path):
    exe = tmp_path / "sidecar" / "python.exe"
    bundled = tmp_path / "tools" / "tools.json"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    bundled.parent.mkdir(parents=True)
    bundled.write_text("{}", encoding="utf-8")

    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)

    assert entrypoint.configure_frozen_tools_manifest() is None
    assert "DESCPY_TOOLS_MANIFEST" not in entrypoint.os.environ


def test_main_runs_uvicorn_without_reload(monkeypatch):
    run = MagicMock()
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.setattr(entrypoint.uvicorn, "run", run)

    entrypoint.main(["--host", "127.0.0.1", "--port", "8123"])

    run.assert_called_once_with(
        entrypoint.app, host="127.0.0.1", port=8123, reload=False, loop=entrypoint.EVENT_LOOP
    )


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has the proactor loop")
@pytest.mark.parametrize("options", [{"loop": entrypoint.EVENT_LOOP}, {"reload": True}])
def test_no_proactor_loop_for_the_sidecar_or_fastapi_dev(options):
    # `fastapi dev` can't choose a loop, so uvicorn's choice for `reload` has to be right.
    loop = uvicorn.Config(entrypoint.app, **options).get_loop_factory()()
    try:
        assert isinstance(loop, asyncio.SelectorEventLoop)
    finally:
        loop.close()


def test_main_configures_frozen_manifest_before_serving(monkeypatch, tmp_path):
    from descpy_api.config import get_settings

    exe = tmp_path / "sidecar" / "descpy-api.exe"
    manifest = tmp_path / "tools" / "tools.json"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    manifest.parent.mkdir(parents=True)
    manifest.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)

    get_settings.cache_clear()
    assert get_settings().tools_manifest is None

    seen_manifest = None

    def fake_run(app_obj, *, host, port, reload, loop):
        nonlocal seen_manifest
        seen_manifest = get_settings().tools_manifest
        assert app_obj is entrypoint.app
        assert (host, port, reload) == ("127.0.0.1", 8000, False)

    monkeypatch.setattr(entrypoint.uvicorn, "run", fake_run)
    try:
        entrypoint.main([])
        assert seen_manifest == manifest.resolve()
    finally:
        get_settings.cache_clear()


def test_output_is_complete_when_the_sidecar_is_killed(tmp_path):
    # The app logs the output through a pipe. Python buffers it, but logging flushes each line.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {key: value for key, value in os.environ.items() if key != "PYTHONUNBUFFERED"}
    process = subprocess.Popen(
        [sys.executable, "-m", "descpy_api.entrypoint", "--port", str(port)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**env, "DESCPY_DATA_DIR": str(tmp_path)},
    )
    try:
        _wait_until_answered(f"http://127.0.0.1:{port}/not-there")
    finally:
        process.kill()
        output, _ = process.communicate(timeout=10)
    assert b"GET /not-there" in output


def _wait_until_answered(url: str, seconds: float = 20) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            httpx.get(url)
            return
        except httpx.TransportError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)
