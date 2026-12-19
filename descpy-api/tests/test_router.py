import pytest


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


def test_each_request_uses_the_current_settings(client, use_manifest, fake_executable):
    for version in ("5.0", "5.1"):
        use_manifest(binary=fake_executable(f"scrcpy {version}"))
        assert client.get("/scrcpy/version").json()["version"] == version


@pytest.mark.parametrize("path", ["/templates", "/sessions", "/events"])
def test_reserved_features_have_no_endpoints(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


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
