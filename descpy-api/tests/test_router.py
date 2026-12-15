import json

import pytest

from descpy_api.config import Settings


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


def test_version_returns_version_and_resolved_path(client, use_manifest, fake_executable):
    binary = fake_executable()
    use_manifest(binary=binary)
    response = client.get("/scrcpy/version")
    assert response.status_code == 200
    assert response.json() == {"version": "5.0", "path": str(binary.resolve())}


def test_failing_binary_returns_502_without_tool_output(client, use_manifest, fake_executable):
    use_manifest(binary=fake_executable("private output", exit_code=9))
    response = client.get("/scrcpy/version")
    assert response.status_code == 502
    assert "exit status 9" in response.json()["detail"]
    assert "private output" not in response.text


def test_missing_binary_returns_503(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.get("/scrcpy/version")
    assert response.status_code == 503
    assert "scrcpy unavailable" in response.json()["detail"]


def test_invalid_manifest_returns_503(client, use_manifest):
    use_manifest(content="{")
    response = client.get("/scrcpy/version")
    assert response.status_code == 503
    assert "manifest" in response.json()["detail"]


def test_root_route_is_removed(client):
    assert client.get("/").status_code == 404


def test_openapi_documents_version_and_error_responses(client):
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
