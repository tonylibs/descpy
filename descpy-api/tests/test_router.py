import json

import pytest
from fastapi.testclient import TestClient

from descpy_api.config import Settings, get_settings
from descpy_api.main import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def configure_manifest(tmp_path, binary):
    manifest = tmp_path / "tools.json"
    manifest.write_text(json.dumps({"scrcpy": {"path": str(binary)}}))
    app.dependency_overrides[get_settings] = lambda: Settings(tools_manifest=manifest)


def test_version(client, tmp_path, fake_executable):
    binary = fake_executable()
    configure_manifest(tmp_path, binary)
    response = client.get("/scrcpy/version")
    assert response.status_code == 200
    assert response.json() == {"version": "5.0", "path": str(binary.resolve())}


def test_failed_binary(client, tmp_path, fake_executable):
    configure_manifest(tmp_path, fake_executable("private output", exit_code=9))
    response = client.get("/scrcpy/version")
    assert response.status_code == 502
    assert "exit status 9" in response.json()["detail"]
    assert "private output" not in response.text


def test_missing_binary(client, tmp_path):
    configure_manifest(tmp_path, tmp_path / "missing.exe")
    response = client.get("/scrcpy/version")
    assert response.status_code == 503
    assert "scrcpy unavailable" in response.json()["detail"]


def test_invalid_manifest(client, tmp_path):
    manifest = tmp_path / "tools.json"
    manifest.write_text("{")
    app.dependency_overrides[get_settings] = lambda: Settings(tools_manifest=manifest)
    response = client.get("/scrcpy/version")
    assert response.status_code == 503
    assert "manifest" in response.json()["detail"]


def test_root_removed(client):
    assert client.get("/").status_code == 404


def test_openapi(client):
    schema = client.get("/openapi.json").json()
    responses = schema["paths"]["/scrcpy/version"]["get"]["responses"]
    model_ref = responses["200"]["content"]["application/json"]["schema"]["$ref"]
    model = schema["components"]["schemas"][model_ref.rsplit("/", 1)[-1]]
    assert set(model["required"]) == {"version", "path"}
    assert model["properties"]["version"]["type"] == "string"
    assert model["properties"]["path"]["type"] == "string"
    for code in ("502", "503"):
        assert responses[code]["description"]
        error_ref = responses[code]["content"]["application/json"]["schema"]["$ref"]
        error_model = schema["components"]["schemas"][error_ref.rsplit("/", 1)[-1]]
        assert "detail" in error_model["required"]
