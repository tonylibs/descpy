import shutil

import pytest
from fastapi.testclient import TestClient

from descpy_api.config import Settings, get_settings
from descpy_api.main import app


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("scrcpy") is None, reason="scrcpy is not on PATH")
def test_real_scrcpy_version():
    app.dependency_overrides[get_settings] = lambda: Settings(tools_manifest=None)
    try:
        with TestClient(app) as client:
            response = client.get("/scrcpy/version")
        assert response.status_code == 200
        assert response.json()["version"]
    finally:
        app.dependency_overrides.clear()
