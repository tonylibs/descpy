import shutil

import pytest

from descpy_api.config import Settings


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
