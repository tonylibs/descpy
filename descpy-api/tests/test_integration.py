import asyncio
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from descpy_api.config import Settings
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.tracker import DeviceFeed
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import launch_scrcpy

HANG_TEST_LAUNCHES = 5


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
def test_real_scrcpy_on_path_reports_version(client, use_settings):
    use_settings(Settings(tools_manifest=None))
    response = client.get("/scrcpy/version")
    assert response.status_code == 200
    assert response.json()["version"]


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
def test_real_scrcpy_on_path_is_healthy(client, use_settings):
    use_settings(Settings(tools_manifest=None))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["healthy"] is True


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH")
def test_real_adb_on_path_lists_devices(client, use_settings):
    use_settings(Settings(tools_manifest=None))
    response = client.get("/devices")
    assert response.status_code == 200
    # Any number of devices may be attached.
    for device in response.json()["devices"]:
        assert device["name"]
        assert device["serial"]
        assert device["state"] in {"ready", "unauthorized", "offline"}


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
@pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH")
def test_real_scrcpy_on_path_lists_the_screens_of_a_device(client, use_settings):
    """Opens no window. `DESCPY_TEST_SERIAL` names the device that may be used."""
    serial = os.environ.get("DESCPY_TEST_SERIAL")
    if not serial:
        pytest.skip("DESCPY_TEST_SERIAL is not set")
    use_settings(Settings(tools_manifest=None))
    response = client.get(f"/devices/{serial}/displays")
    assert response.status_code == 200
    displays = response.json()["displays"]
    assert displays[0]["id"] == 0
    assert displays[0]["size"]


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
@pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH")
def test_real_scrcpy_on_path_lists_the_apps_of_a_device(client, use_settings):
    """Opens no window. `DESCPY_TEST_SERIAL` names the device that may be used."""
    serial = os.environ.get("DESCPY_TEST_SERIAL")
    if not serial:
        pytest.skip("DESCPY_TEST_SERIAL is not set")
    use_settings(Settings(tools_manifest=None))
    response = client.get(f"/devices/{serial}/apps")
    assert response.status_code == 200
    apps = response.json()["apps"]
    # Every phone has at least its settings app.
    assert "com.android.settings" in {app["package"] for app in apps if app["kind"] == "system"}
    assert all(app["name"] for app in apps)


@pytest.mark.integration
@pytest.mark.anyio
@pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH")
async def test_real_adb_on_path_reports_device_changes():
    feed = await DeviceFeed.open(AdbServer(ProcessRunner()))
    try:
        devices = await asyncio.wait_for(feed.next(), 10)
        assert devices is not None
        assert [device.serial for device in devices] == sorted(d.serial for d in devices)
        assert all(device.name for device in devices)
    finally:
        feed.close()


@pytest.mark.integration
@pytest.mark.anyio
@pytest.mark.skipif(sys.platform != "win32", reason="the hang only affects Windows")
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
@pytest.mark.skipif(shutil.which("adb") is None, reason="adb is not on PATH")
async def test_real_scrcpy_exits_after_failed_connection(spawned):
    """Without the SDL variable most launches never exit (see ADR-0003).

    The hang is a race, so launch several times. The first launch may start the adb server,
    which takes long enough to avoid it.
    """
    scrcpy, adb = Path(shutil.which("scrcpy")), Path(shutil.which("adb"))
    try:
        for _ in range(HANG_TEST_LAUNCHES):
            await launch_scrcpy(
                ProcessRunner(), scrcpy, ["--serial=descpy-no-such-device"], adb=adb
            )
            process = spawned[-1][2]
            assert process.wait(timeout=15) == 1
    except subprocess.TimeoutExpired:
        pytest.fail("scrcpy did not exit after a failed connection")
    finally:
        for _args, _kwargs, process in spawned:
            process.kill()
