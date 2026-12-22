"""HTTP API tests for `/camera/*`."""

import contextlib
import sqlite3
import time

import pytest
from web_pages import WEB_PAGE_HEADERS

from descpy_api.infrastructure.scrcpy import adapter

SERIAL = "1A2B3C4D"
SETTINGS_URL = "/camera/settings"
RUN_URL = "/camera/run"
DEFAULTS = {"facing": "back", "quality": "1080p", "rotation": 0, "microphone": False}
CUSTOM = {"facing": "front", "quality": "720p", "rotation": 90, "microphone": True}
DEFAULT_FLAGS = [
    "--camera-ar=16:9",
    "--camera-facing=back",
    "--max-size=1920",
    "--no-audio",
    "--orientation=0",
    "--video-source=camera",
]
NOT_OPENED = (
    "The camera couldn't be opened. Close other apps that use the camera or choose a lower "
    "quality, then try again."
)


@pytest.fixture
def use_phone(use_manifest, fake_adb, fake_executable):
    """Attach a phone with the given version reply, and use the given fake scrcpy."""

    def apply(serial=SERIAL, android="31\n12", **scrcpy):
        adb = fake_adb(androids={serial: {"output": android}})
        use_manifest(binary=fake_executable(**scrcpy), adb=adb)
        return adb

    return apply


def scrcpy_calls(spawned):
    return [call for call in spawned if any("--video-source" in arg for arg in call[0][0])]


def flags(spawned):
    [(args, _kwargs, _process)] = scrcpy_calls(spawned)
    return sorted(arg for arg in args[0][1:] if not arg.startswith("--serial="))


def break_storage(data_dir):
    data_dir.mkdir(exist_ok=True)
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)


# Settings


def test_first_use_returns_defaults_without_a_device(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing-scrcpy", adb=tmp_path / "missing-adb")
    response = client.get(SETTINGS_URL)
    assert response.status_code == 200
    assert response.json() == DEFAULTS


def test_unreadable_storage_returns_503(client, data_dir):
    break_storage(data_dir)
    response = client.get(SETTINGS_URL)
    assert response.status_code == 503
    assert response.json() == {"detail": "storage unavailable"}


def test_outdated_stored_value_falls_back(client, use_phone, data_dir):
    use_phone()
    assert client.post(RUN_URL, json={"serial": SERIAL, **CUSTOM}).status_code == 202
    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute("UPDATE camera_settings SET rotation = 45")
        connection.commit()
    assert client.get(SETTINGS_URL).json() == {**CUSTOM, "rotation": 0}


# Opening the camera


def test_opens_with_defaults_while_scrcpy_keeps_running(client, use_phone, spawned, monkeypatch):
    monkeypatch.setattr(adapter, "WATCH_SECONDS", 0.3)
    adb = use_phone(sleep=True)

    response = client.post(RUN_URL, json={"serial": SERIAL})

    assert response.status_code == 202
    assert flags(spawned) == DEFAULT_FLAGS
    [(args, kwargs, process)] = scrcpy_calls(spawned)
    assert f"--serial={SERIAL}" in args[0]
    assert kwargs["env"]["ADB"] == str(adb.resolve())
    assert kwargs["env"]["SDL_WINDOWS_DETECT_DEVICE_HOTPLUG"] == "0"
    assert process.returncode is None


def test_watches_for_ten_seconds():
    assert adapter.WATCH_SECONDS == 10


def test_window_closed_right_away_is_no_failure(client, use_phone):
    use_phone(exit_code=0)
    started = time.monotonic()
    assert client.post(RUN_URL, json={"serial": SERIAL}).status_code == 202
    assert time.monotonic() - started < 8


def test_saves_the_settings_without_affecting_mirror_and_dex(client, use_phone, spawned):
    use_phone()
    before = [client.get(url).json() for url in ("/mirror/settings", "/dex/settings")]

    assert client.post(RUN_URL, json={"serial": SERIAL, **CUSTOM}).status_code == 202

    assert flags(spawned) == [
        "--camera-ar=16:9",
        "--camera-facing=front",
        "--max-size=1280",
        "--orientation=90",
        "--video-source=camera",
    ]
    assert client.get(SETTINGS_URL).json() == CUSTOM
    assert [client.get(url).json() for url in ("/mirror/settings", "/dex/settings")] == before


@pytest.mark.parametrize("exit_code", [1, 2])
def test_camera_that_does_not_open_returns_502(client, use_phone, caplog, exit_code):
    use_phone(output="private output", exit_code=exit_code)
    response = client.post(RUN_URL, json={"serial": SERIAL, **CUSTOM})
    assert response.status_code == 502
    assert response.json() == {"detail": NOT_OPENED}
    assert f"exit status {exit_code}" in caplog.text
    assert client.get(SETTINGS_URL).json() == DEFAULTS


def test_android_11_is_refused(client, use_phone, spawned):
    use_phone(android="30\n11")
    response = client.post(RUN_URL, json={"serial": SERIAL, **CUSTOM})
    assert response.status_code == 409
    assert response.json() == {
        "detail": "Camera needs Android 12 or later. This phone has Android 11."
    }
    assert scrcpy_calls(spawned) == []
    assert client.get(SETTINGS_URL).json() == DEFAULTS


def test_device_that_is_not_attached_returns_502(client, use_phone, spawned):
    use_phone()
    response = client.post(RUN_URL, json={"serial": "other"})
    assert response.status_code == 502
    assert response.json() == {
        "detail": "The phone didn't answer. Check that it is connected, then try again."
    }
    assert scrcpy_calls(spawned) == []


@pytest.mark.parametrize("missing", ["binary", "adb"])
def test_missing_tool_returns_503(
    client, use_manifest, fake_adb, fake_executable, tmp_path, spawned, missing
):
    tools = {
        "binary": fake_executable(),
        "adb": fake_adb(androids={SERIAL: {"output": "31\n12"}}),
        missing: tmp_path / "missing",
    }
    use_manifest(**tools)
    response = client.post(RUN_URL, json={"serial": SERIAL, **CUSTOM})
    assert response.status_code == 503
    assert response.json()["detail"].endswith("unavailable: manifest binary not found")
    assert scrcpy_calls(spawned) == []
    assert client.get(SETTINGS_URL).json() == DEFAULTS


def test_opens_even_if_settings_cannot_be_saved(client, use_phone, data_dir, spawned, caplog):
    break_storage(data_dir)
    use_phone()
    assert client.post(RUN_URL, json={"serial": SERIAL}).status_code == 202
    assert len(scrcpy_calls(spawned)) == 1
    assert "could not save the settings of camera" in caplog.text


@pytest.mark.parametrize(
    "serial", ["192.168.1.2:5555", "adb-X (2)._adb-tls-connect._tcp", "--record=x.mp4"]
)
def test_passes_serial_as_single_argument(client, use_phone, spawned, serial):
    use_phone(serial)
    assert client.post(RUN_URL, json={"serial": serial}).status_code == 202
    assert f"--serial={serial}" in scrcpy_calls(spawned)[0][0][0]
    assert flags(spawned) == DEFAULT_FLAGS


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="no-body"),
        pytest.param({}, id="no-serial"),
        pytest.param({"serial": ""}, id="empty-serial"),
        pytest.param({"serial": "1A\x002B"}, id="nul-serial"),
        pytest.param({"serial": SERIAL, "camera_id": "0"}, id="unknown-field"),
        pytest.param({"serial": SERIAL, "facing": "external"}, id="bad-facing"),
        pytest.param({"serial": SERIAL, "quality": "4K"}, id="bad-quality"),
        pytest.param({"serial": SERIAL, "rotation": 45}, id="bad-rotation"),
        pytest.param({"serial": SERIAL, "rotation": "90"}, id="string-rotation"),
        pytest.param({"serial": SERIAL, "rotation": False}, id="bool-rotation"),
        pytest.param({"serial": SERIAL, "rotation": None}, id="null-rotation"),
        pytest.param({"serial": SERIAL, "microphone": "on"}, id="string-microphone"),
        pytest.param({"serial": SERIAL, "microphone": 1}, id="int-microphone"),
    ],
)
def test_rejects_invalid_bodies(client, use_phone, spawned, body):
    use_phone()
    assert client.post(RUN_URL, json=body).status_code == 422
    assert spawned == []
    assert client.get(SETTINGS_URL).json() == DEFAULTS


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_rejects_web_pages(client, use_phone, spawned, headers):
    use_phone()
    assert client.get(SETTINGS_URL, headers=headers).status_code == 403
    assert client.post(RUN_URL, json={"serial": SERIAL}, headers=headers).status_code == 403
    assert spawned == []


def test_openapi_documents_camera(client):
    schema = client.get("/openapi.json").json()
    run = schema["paths"][RUN_URL]["post"]["responses"]
    assert set(run) == {"202", "403", "409", "422", "502", "503"}
    assert set(schema["paths"][SETTINGS_URL]["get"]["responses"]) == {"200", "403", "503"}
    components = schema["components"]["schemas"]
    assert components["CameraFacing"]["enum"] == ["back", "front"]
    assert components["CameraQuality"]["enum"] == ["720p", "1080p", "1440p"]
    assert components["CameraRotation"]["enum"] == [0, 90, 180, 270]
    assert components["CameraRunRequest"]["required"] == ["serial"]
