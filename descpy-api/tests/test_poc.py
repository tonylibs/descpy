import pytest
from web_pages import WEB_PAGE_HEADERS


def test_mirror_launches_scrcpy_without_waiting(client, use_manifest, fake_executable, spawned):
    binary = fake_executable(sleep=True)
    use_manifest(binary=binary)
    response = client.post("/poc/mirror")
    assert response.status_code == 202
    [(args, _kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0] == [str(binary.resolve()), "--max-size=1024", "--window-title=descpy-poc"]


@pytest.mark.parametrize(
    "serial", ["1A2B3C4D", "192.168.1.2:5555", "adb-X (2)._adb-tls-connect._tcp", "--record=x.mp4"]
)
def test_mirror_passes_the_serial_as_one_argument(
    client, use_manifest, fake_executable, spawned, serial
):
    use_manifest(binary=fake_executable())
    response = client.post("/poc/mirror", json={"serial": serial})
    assert response.status_code == 202
    [(args, _kwargs, _process)] = spawned
    assert args[0][1:] == ["--max-size=1024", f"--serial={serial}", "--window-title=descpy-poc"]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"serial": ""}, id="empty-serial"),
        pytest.param({"serial": "1A\x002B"}, id="nul"),
        pytest.param({"serial": 5}, id="not-a-string"),
        pytest.param({}, id="no-serial"),
        pytest.param({"serial": "1A2B3C4D", "record": "x.mp4"}, id="unknown-field"),
    ],
)
def test_mirror_rejects_an_invalid_body(client, use_manifest, fake_executable, spawned, body):
    use_manifest(binary=fake_executable())
    assert client.post("/poc/mirror", json=body).status_code == 422
    assert spawned == []


def test_mirror_uses_the_adb_of_the_sidecar(
    client, use_manifest, fake_executable, fake_adb, spawned
):
    adb = fake_adb()
    use_manifest(binary=fake_executable(), adb=adb)
    client.post("/poc/mirror")
    [(_args, kwargs, _process)] = spawned
    assert kwargs["env"]["ADB"] == str(adb.resolve())


def test_mirror_missing_adb_returns_503(client, use_manifest, fake_executable, tmp_path, spawned):
    use_manifest(binary=fake_executable(), adb=tmp_path / "missing.exe")
    response = client.post("/poc/mirror")
    assert response.status_code == 503
    assert "adb unavailable" in response.json()["detail"]
    assert spawned == []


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


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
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
