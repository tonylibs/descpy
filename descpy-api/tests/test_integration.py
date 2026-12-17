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
