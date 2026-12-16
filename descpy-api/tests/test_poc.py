import pytest


def test_mirror_launches_scrcpy_without_waiting(client, use_manifest, fake_executable, spawned):
    binary = fake_executable(sleep=True)
    use_manifest(binary=binary)
    response = client.post("/poc/mirror")
    assert response.status_code == 202
    [(args, _kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0] == [str(binary.resolve()), "--window-title=descpy-poc", "--max-size=1024"]


def test_mirror_missing_binary_returns_503(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.post("/poc/mirror")
    assert response.status_code == 503
    assert "scrcpy unavailable" in response.json()["detail"]


def test_mirror_unstartable_binary_returns_503(client, use_manifest, tmp_path):
    binary = tmp_path / "scrcpy.exe"
    binary.write_text("not an executable")
    use_manifest(binary=binary)
    response = client.post("/poc/mirror")
    assert response.status_code == 503
    assert "could not be started" in response.json()["detail"]


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({"Origin": "https://evil.example"}, id="other-site"),
        pytest.param({"Origin": "http://127.0.0.1:3000"}, id="other-local-port"),
        pytest.param({"Origin": "null"}, id="opaque-origin"),
        pytest.param({"Host": "evil.example:8000"}, id="dns-rebinding"),
        pytest.param(
            {"Host": "evil.example:8000", "Origin": "http://evil.example:8000"},
            id="dns-rebinding-same-origin",
        ),
    ],
)
def test_mirror_rejects_web_pages(client, use_manifest, fake_executable, spawned, headers):
    use_manifest(binary=fake_executable())
    response = client.post("/poc/mirror", headers=headers)
    assert response.status_code == 403
    assert spawned == []


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({"Origin": "http://127.0.0.1:8000"}, id="api-docs-page"),
        pytest.param({"Host": "localhost:8000"}, id="localhost"),
    ],
)
def test_mirror_accepts_local_callers(client, use_manifest, fake_executable, spawned, headers):
    use_manifest(binary=fake_executable())
    assert client.post("/poc/mirror", headers=headers).status_code == 202
    assert len(spawned) == 1
