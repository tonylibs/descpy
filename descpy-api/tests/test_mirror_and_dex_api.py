"""HTTP API tests for `/mirror/*`, `/dex/*`, and `/devices/{serial}/displays`."""

import contextlib
import sqlite3
import time

import pytest
from sound_processes import without_sound

SERIAL = "1A2B3C4D"
MIRROR_SETTINGS_URL = "/mirror/settings"
MIRROR_RUN_URL = "/mirror/run"
DEX_SETTINGS_URL = "/dex/settings"
DEX_RUN_URL = "/dex/run"
DISPLAYS_URL = f"/devices/{SERIAL}/displays"

DEFAULT_MIRROR_JSON = {
    "display_id": 0,
    "quality": "balanced",
    "audio": True,
    "phone_screen": "on",
    "window_mode": "normal",
}
DEFAULT_DEX_JSON = {
    "resolution": "1920x1080",
    "on_close": "move",
    "audio": True,
    "window_mode": "normal",
}
DEFAULT_MIRROR_FLAGS = [
    "--display-id=0",
    "--max-fps=60.0",
    "--max-size=1600",
    "--no-audio",
    "--stay-awake",
    "--video-bit-rate=8M",
]
DEFAULT_DEX_FLAGS = [
    "--display-ime-policy=fallback",
    "--new-display=1920x1080/160",
    "--no-audio",
    "--no-vd-destroy-content",
]


def _flags(spawned) -> list[str]:
    [(args, _kwargs, _process)] = without_sound(spawned)
    return sorted(arg for arg in args[0][1:] if not arg.startswith("--serial="))


# Settings endpoints (GET /mirror/settings, GET /dex/settings)


def test_first_use_returns_defaults_without_touching_tools(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing-scrcpy", adb=tmp_path / "missing-adb")

    mirror = client.get(MIRROR_SETTINGS_URL)
    dex = client.get(DEX_SETTINGS_URL)

    assert mirror.status_code == 200
    assert mirror.json() == DEFAULT_MIRROR_JSON
    assert dex.status_code == 200
    assert dex.json() == DEFAULT_DEX_JSON


@pytest.mark.parametrize("url", [MIRROR_SETTINGS_URL, DEX_SETTINGS_URL])
def test_settings_endpoint_returns_503_when_storage_cannot_be_read(client, data_dir, url):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)

    response = client.get(url)

    assert response.status_code == 503
    assert response.json() == {"detail": "storage unavailable"}


# Mirror run & persistence


def test_run_mirror_with_defaults_and_does_not_wait(client, use_manifest, fake_executable, spawned):
    use_manifest(binary=fake_executable(sleep=True))
    started = time.monotonic()

    response = client.post(MIRROR_RUN_URL, json={"serial": SERIAL})

    assert response.status_code == 202
    assert time.monotonic() - started < 1.5
    assert _flags(spawned) == DEFAULT_MIRROR_FLAGS
    assert f"--serial={SERIAL}" in spawned[0][0][0]


def test_run_mirror_saves_settings_without_affecting_dex(
    client, use_manifest, fake_executable, spawned
):
    use_manifest(binary=fake_executable())
    body = {
        "serial": SERIAL,
        "display_id": 2,
        "quality": "low",
        "audio": False,
        "phone_screen": "off",
        "window_mode": "fullscreen",
    }

    response = client.post(MIRROR_RUN_URL, json=body)

    assert response.status_code == 202
    assert _flags(spawned) == [
        "--display-id=2",
        "--fullscreen",
        "--max-fps=30.0",
        "--max-size=1024",
        "--no-audio",
        "--stay-awake",
        "--turn-screen-off",
        "--video-bit-rate=2M",
    ]
    assert client.get(MIRROR_SETTINGS_URL).json() == {
        "display_id": 2,
        "quality": "low",
        "audio": False,
        "phone_screen": "off",
        "window_mode": "fullscreen",
    }
    assert client.get(DEX_SETTINGS_URL).json() == DEFAULT_DEX_JSON


def test_omitted_mirror_fields_use_defaults_not_saved_values(
    client, use_manifest, fake_executable, spawned
):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN_URL, json={"serial": SERIAL, "audio": False}).status_code == 202
    spawned.clear()

    assert client.post(MIRROR_RUN_URL, json={"serial": SERIAL}).status_code == 202
    assert _flags(spawned) == DEFAULT_MIRROR_FLAGS
    assert client.get(MIRROR_SETTINGS_URL).json() == DEFAULT_MIRROR_JSON


# Dex run & persistence


def test_run_dex_with_custom_settings_and_saves_independently(
    client, use_manifest, fake_executable, spawned
):
    use_manifest(binary=fake_executable())
    body = {
        "serial": SERIAL,
        "resolution": "2560x1440",
        "on_close": "close",
        "audio": False,
        "window_mode": "always_on_top",
    }

    response = client.post(DEX_RUN_URL, json=body)

    assert response.status_code == 202
    assert _flags(spawned) == [
        "--always-on-top",
        "--display-ime-policy=fallback",
        "--new-display=2560x1440/213",
        "--no-audio",
    ]
    assert client.get(DEX_SETTINGS_URL).json() == {
        "resolution": "2560x1440",
        "on_close": "close",
        "audio": False,
        "window_mode": "always_on_top",
    }
    assert client.get(MIRROR_SETTINGS_URL).json() == DEFAULT_MIRROR_JSON


def test_run_dex_with_defaults(client, use_manifest, fake_executable, spawned):
    use_manifest(binary=fake_executable())

    response = client.post(DEX_RUN_URL, json={"serial": SERIAL})

    assert response.status_code == 202
    assert _flags(spawned) == DEFAULT_DEX_FLAGS


# Storage fallback & resilient saving


def test_outdated_stored_rows_fall_back_per_field_over_http(
    client, use_manifest, fake_executable, data_dir
):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN_URL, json={"serial": SERIAL, "audio": False}).status_code == 202
    assert client.post(DEX_RUN_URL, json={"serial": SERIAL, "on_close": "close"}).status_code == 202

    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute("UPDATE mirror_settings SET quality = 'gone' WHERE id = 1")
        connection.execute("UPDATE dex_settings SET resolution = 'gone' WHERE id = 1")
        connection.commit()

    assert client.get(MIRROR_SETTINGS_URL).json() == {**DEFAULT_MIRROR_JSON, "audio": False}
    assert client.get(DEX_SETTINGS_URL).json() == {**DEFAULT_DEX_JSON, "on_close": "close"}


@pytest.mark.parametrize(
    ("url", "log_text"),
    [
        (MIRROR_RUN_URL, "could not save the settings of mirror"),
        (DEX_RUN_URL, "could not save the settings of dex"),
    ],
)
def test_starts_even_if_settings_cannot_be_saved(
    client, use_manifest, fake_executable, data_dir, spawned, caplog, url, log_text
):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)
    use_manifest(binary=fake_executable())

    response = client.post(url, json={"serial": SERIAL})

    assert response.status_code == 202
    assert len(without_sound(spawned)) == 1
    assert log_text in caplog.text


# Odd serials, validation, ADB env, missing tools


@pytest.mark.parametrize(
    "serial", ["192.168.1.2:5555", "adb-X (2)._adb-tls-connect._tcp", "--record=x.mp4"]
)
def test_passes_serial_as_single_argument(client, use_manifest, fake_executable, spawned, serial):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN_URL, json={"serial": serial}).status_code == 202
    assert f"--serial={serial}" in spawned[0][0][0]
    assert _flags(spawned) == DEFAULT_MIRROR_FLAGS


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="no-body"),
        pytest.param({}, id="no-serial"),
        pytest.param({"serial": ""}, id="empty-serial"),
        pytest.param({"serial": "1A\x002B"}, id="nul-serial"),
        pytest.param({"serial": 5}, id="non-string-serial"),
        pytest.param({"serial": SERIAL, "record": "x.mp4"}, id="unknown-field"),
        pytest.param({"serial": SERIAL, "display_id": -1}, id="negative-display"),
        pytest.param({"serial": SERIAL, "display_id": "2"}, id="string-display"),
        pytest.param({"serial": SERIAL, "display_id": True}, id="bool-display"),
        pytest.param({"serial": SERIAL, "quality": "ultra"}, id="bad-quality"),
        pytest.param({"serial": SERIAL, "audio": "off"}, id="string-audio"),
        pytest.param({"serial": SERIAL, "phone_screen": "dim"}, id="bad-phone-screen"),
        pytest.param({"serial": SERIAL, "window_mode": "maximized"}, id="bad-window-mode"),
    ],
)
def test_mirror_run_rejects_invalid_bodies(client, use_manifest, fake_executable, spawned, body):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN_URL, json=body).status_code == 422
    assert spawned == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="no-serial"),
        pytest.param({"serial": SERIAL, "resolution": "800x600"}, id="bad-resolution"),
        pytest.param({"serial": SERIAL, "on_close": "destroy"}, id="bad-on-close"),
        pytest.param({"serial": SERIAL, "audio": 0}, id="int-audio"),
        pytest.param({"serial": SERIAL, "display_id": 0}, id="mirror-only-field"),
    ],
)
def test_dex_run_rejects_invalid_bodies(client, use_manifest, fake_executable, spawned, body):
    use_manifest(binary=fake_executable())
    assert client.post(DEX_RUN_URL, json=body).status_code == 422
    assert spawned == []


@pytest.mark.parametrize("url", [MIRROR_RUN_URL, DEX_RUN_URL])
def test_run_passes_sidecar_adb_and_fails_503_when_missing(
    client, use_manifest, fake_executable, fake_adb, tmp_path, spawned, url
):
    adb = fake_adb()
    use_manifest(binary=fake_executable(), adb=adb)
    assert client.post(url, json={"serial": SERIAL}).status_code == 202
    assert spawned[0][1]["env"]["ADB"] == str(adb.resolve())

    spawned.clear()
    use_manifest(binary=fake_executable(), adb=tmp_path / "missing-adb")
    assert client.post(url, json={"serial": SERIAL}).status_code == 503
    # The sound of the first window can still start.
    assert without_sound(spawned) == []

    use_manifest(binary=tmp_path / "missing-scrcpy", adb=adb)
    assert client.post(url, json={"serial": SERIAL}).status_code == 503
    assert without_sound(spawned) == []


# Device displays (GET /devices/{serial}/displays)


def test_lists_device_displays_sorted_main_first(client, use_manifest, fake_executable):
    scrcpy = fake_executable(
        output=(
            "INFO: List of displays:\n"
            "    --display-id=2    (1280x720)\n"
            "    --display-id=0    (1080x2400)\n"
            "    --display-id=5    (size unknown)\n"
        )
    )
    use_manifest(binary=scrcpy)

    response = client.get(DISPLAYS_URL)

    assert response.status_code == 200
    assert response.json() == {
        "displays": [
            {"id": 0, "size": "1080x2400"},
            {"id": 2, "size": "1280x720"},
            {"id": 5, "size": None},
        ]
    }


def test_displays_returns_502_without_tool_output_on_failure(client, use_manifest, fake_executable):
    use_manifest(binary=fake_executable(output="ERROR: private stack trace", exit_code=1))

    response = client.get(DISPLAYS_URL)

    assert response.status_code == 502
    assert "private stack trace" not in response.text


def test_displays_returns_503_when_tool_missing(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing-scrcpy")

    response = client.get(DISPLAYS_URL)

    assert response.status_code == 503
    assert "detail" in response.json()


# Web page protection


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("GET", MIRROR_SETTINGS_URL, None),
        ("POST", MIRROR_RUN_URL, {"serial": SERIAL}),
        ("GET", DEX_SETTINGS_URL, None),
        ("POST", DEX_RUN_URL, {"serial": SERIAL}),
        ("GET", DISPLAYS_URL, None),
    ],
)
def test_rejects_web_pages(client, use_manifest, fake_executable, spawned, method, url, body):
    use_manifest(binary=fake_executable())

    for headers in ({"Origin": "https://evil.example"}, {"Host": "evil.example"}):
        response = client.request(method, url, json=body, headers=headers)
        assert response.status_code == 403
    assert spawned == []


# OpenAPI schema self-documentation


def test_openapi_exposes_typed_mirror_dex_and_display_endpoints(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/mirror/settings" in paths
    assert "/mirror/run" in paths
    assert "/dex/settings" in paths
    assert "/dex/run" in paths
    assert "/devices/{serial}/displays" in paths
    assert "/features" not in paths

    components = schema["components"]["schemas"]
    assert set(components["MirrorQuality"]["enum"]) == {"best", "balanced", "low"}
    assert set(components["PhoneScreen"]["enum"]) == {"on", "off"}
    assert set(components["DexResolution"]["enum"]) == {"1280x720", "1920x1080", "2560x1440"}
    assert set(components["DexOnClose"]["enum"]) == {"move", "close"}
    assert set(components["WindowMode"]["enum"]) == {"normal", "always_on_top", "fullscreen"}
