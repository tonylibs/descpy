import json
import threading

import fastapi.routing
import pytest
from web_pages import WEB_PAGE_HEADERS

from descpy_api.config import Settings
from descpy_api.infrastructure.adb.tracker import DeviceFeed

READY_LINE = "1A2B3C4D               device product:shiba model:Pixel_8 device:shiba"


def device(name, serial, state, android_version=None, api_level=None):
    return {
        "name": name,
        "serial": serial,
        "state": state,
        "android_version": android_version,
        "api_level": api_level,
    }


def test_lists_devices_in_each_state(client, use_manifest, fake_adb):
    use_manifest(
        adb=fake_adb(
            READY_LINE,
            "R5CT1234               unauthorized transport_id:2",
            "5E6F                   offline model:Moto_G transport_id:3",
            names={"1A2B3C4D": {"output": "Work phone"}},
            androids={"1A2B3C4D": {"output": "34\n14"}},
        )
    )
    response = client.get("/devices")
    assert response.status_code == 200
    assert response.json() == {
        "devices": [
            device("Work phone", "1A2B3C4D", "ready", "14", 34),
            device("Moto G", "5E6F", "offline"),
            device("R5CT1234", "R5CT1234", "unauthorized"),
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
    response = schema["components"]["schemas"]["DeviceResponse"]
    assert set(response["required"]) == {"name", "serial", "state", "android_version", "api_level"}
    states = schema["components"]["schemas"]["DeviceState"]["enum"]
    assert states == ["ready", "unauthorized", "offline"]


# GET /devices/events


def events(response):
    """Return the data of each event in a finished event stream."""
    return [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]


def later(seconds, action):
    timer = threading.Timer(seconds, action)
    timer.start()
    return timer


def test_streams_each_new_device_list(client, use_manifest, fake_adb, fake_tracker, monkeypatch):
    tracker = fake_tracker()
    tracker.send(READY_LINE)
    use_manifest(
        adb=fake_adb(
            tracker=tracker,
            names={"1A2B3C4D": {"output": "Work phone"}},
            androids={"1A2B3C4D": {"output": "30\n11"}},
        )
    )

    wait_for_devices = DeviceFeed.next

    async def unplug_after_first_list(feed):
        # A list that comes too soon after another one replaces it, so wait for the first.
        devices = await wait_for_devices(feed)
        if devices:
            tracker.send()
            tracker.end()
        return devices

    monkeypatch.setattr(DeviceFeed, "next", unplug_after_first_list)
    response = client.get("/devices/events")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert events(response) == [
        {"devices": [device("Work phone", "1A2B3C4D", "ready", "11", 30)]},
        {"devices": []},
    ]


def test_idle_stream_sends_comments(client, use_manifest, fake_adb, fake_tracker, monkeypatch):
    monkeypatch.setattr(fastapi.routing, "_PING_INTERVAL", 0.05)
    tracker = fake_tracker()
    tracker.send()
    use_manifest(adb=fake_adb(tracker=tracker))
    timer = later(0.8, tracker.end)
    response = client.get("/devices/events")
    timer.join()
    assert events(response) == [{"devices": []}]
    assert ": ping" in response.text


def test_stream_without_adb_returns_503(client, use_manifest, tmp_path):
    use_manifest(adb=tmp_path / "missing.exe")
    response = client.get("/devices/events")
    assert response.status_code == 503
    assert response.json() == {"detail": "adb unavailable: manifest binary not found"}


def test_stream_returns_502_when_adb_ends_at_once(client, use_manifest, fake_adb, fake_tracker):
    tracker = fake_tracker()
    tracker.end(1)
    use_manifest(adb=fake_adb(tracker=tracker))
    response = client.get("/devices/events")
    assert response.status_code == 502
    assert response.json() == {"detail": "adb track-devices command ended"}


def test_stream_returns_502_without_unreadable_output(client, use_manifest, fake_adb, fake_tracker):
    tracker = fake_tracker()
    tracker.send_raw(b"private output")
    use_manifest(adb=fake_adb(tracker=tracker))
    response = client.get("/devices/events")
    assert response.status_code == 502
    assert "private output" not in response.text


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_stream_rejects_web_pages(client, use_manifest, fake_adb, fake_tracker, spawned, headers):
    tracker = fake_tracker()
    tracker.send(READY_LINE)
    use_manifest(adb=fake_adb(tracker=tracker))
    response = client.get("/devices/events", headers=headers)
    assert response.status_code == 403
    assert "1A2B3C4D" not in response.text
    assert spawned == []


def test_openapi_documents_the_device_stream(client):
    operation = client.get("/openapi.json").json()["paths"]["/devices/events"]["get"]
    assert set(operation["responses"]) == {"200", "403", "502", "503"}
    assert "text/event-stream" in operation["responses"]["200"]["content"]
