import pytest
from web_pages import WEB_PAGE_HEADERS

from descpy_api.config import Settings

READY_LINE = "1A2B3C4D               device product:shiba model:Pixel_8 device:shiba"


def test_lists_devices_in_each_state(client, use_manifest, fake_adb):
    use_manifest(
        adb=fake_adb(
            READY_LINE,
            "R5CT1234               unauthorized transport_id:2",
            "5E6F                   offline model:Moto_G transport_id:3",
            names={"1A2B3C4D": {"output": "Work phone"}},
        )
    )
    response = client.get("/devices")
    assert response.status_code == 200
    assert response.json() == {
        "devices": [
            {"name": "Work phone", "serial": "1A2B3C4D", "state": "ready"},
            {"name": "R5CT1234", "serial": "R5CT1234", "state": "unauthorized"},
            {"name": "Moto G", "serial": "5E6F", "state": "offline"},
        ]
    }


def test_no_devices_is_an_empty_list(client, use_manifest, fake_adb):
    use_manifest(adb=fake_adb())
    response = client.get("/devices")
    assert response.status_code == 200
    assert response.json() == {"devices": []}


def test_missing_adb_returns_503(client, use_manifest, tmp_path):
    use_manifest(adb=tmp_path / "missing.exe")
    response = client.get("/devices")
    assert response.status_code == 503
    assert response.json() == {"detail": "adb unavailable: manifest binary not found"}


def test_manifest_without_adb_does_not_fall_back_to_path(client, use_manifest):
    use_manifest(content='{"scrcpy": {"path": "scrcpy.exe"}}')
    response = client.get("/devices")
    assert response.status_code == 503
    assert response.json() == {"detail": "adb unavailable: manifest missing adb.path"}


def test_adb_comes_from_path_without_a_manifest(client, use_settings, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    use_settings(Settings(tools_manifest=None))
    response = client.get("/devices")
    assert response.status_code == 503
    assert response.json() == {"detail": "adb unavailable: binary not found on PATH"}


@pytest.mark.parametrize("exit_code", [0, 1])
def test_failing_adb_returns_502_without_its_output(client, use_manifest, fake_adb, exit_code):
    use_manifest(adb=fake_adb(devices={"output": "private output", "exit_code": exit_code}))
    response = client.get("/devices")
    assert response.status_code == 502
    assert "adb devices" in response.json()["detail"]
    assert "private output" not in response.text


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_rejects_web_pages(client, use_manifest, fake_adb, spawned, headers):
    use_manifest(adb=fake_adb(READY_LINE))
    response = client.get("/devices", headers=headers)
    assert response.status_code == 403
    assert "1A2B3C4D" not in response.text
    assert spawned == []


def test_openapi_documents_devices(client):
    schema = client.get("/openapi.json").json()
    responses = schema["paths"]["/devices"]["get"]["responses"]
    assert set(responses) == {"200", "403", "502", "503"}
    device = schema["components"]["schemas"]["DeviceResponse"]
    assert set(device["required"]) == {"name", "serial", "state"}
    states = schema["components"]["schemas"]["DeviceState"]["enum"]
    assert states == ["ready", "unauthorized", "offline"]
