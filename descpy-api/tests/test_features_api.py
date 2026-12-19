"""The features endpoints, with fake executables and a real database."""

import sqlite3
from contextlib import closing

import pytest
from web_pages import WEB_PAGE_HEADERS

from descpy_api.domain.features.catalogue import DEX, MIRROR

SERIAL = "1A2B3C4D"
MIRROR_RUN = "/features/mirror/run"
SCREENS = "/features/mirror/options/screen/choices"
TWO_DISPLAYS = "    --display-id=0    (1080x2400)\n    --display-id=2    (1280x720)"
MIRROR_FLAGS = [
    "--display-id=0",
    "--max-fps=60.0",
    "--max-size=1600",
    "--stay-awake",
    "--video-bit-rate=8M",
]


def values(client):
    """Return the filled-in values of every feature."""
    features = client.get("/features").json()["features"]
    return {f["id"]: {o["id"]: o["value"] for o in f["options"]} for f in features}


def flags(spawned):
    """Return the arguments of the only process that was started, without the serial."""
    [(args, _kwargs, _process)] = spawned
    return [arg for arg in args[0][1:] if not arg.startswith("--serial=")]


# GET /features


def test_lists_features_without_starting_anything(client, spawned):
    response = client.get("/features")
    assert response.status_code == 200
    [mirror, dex] = response.json()["features"]
    assert (mirror["id"], mirror["name"]) == ("mirror", "Mirror")
    assert mirror["description"]
    assert mirror["options"][0] == {
        "id": "screen",
        "name": "Screen",
        "choices": [{"value": "0", "name": "Main screen"}],
        "default": "0",
        "value": "0",
        "depends_on_device": True,
    }
    assert dex["options"][2] == {
        "id": "audio",
        "name": "Audio",
        "choices": [{"value": "on", "name": "On"}, {"value": "off", "name": "Off"}],
        "default": "on",
        "value": "on",
        "depends_on_device": False,
    }
    assert values(client) == {"mirror": MIRROR.complete({}), "dex": DEX.complete({})}
    assert spawned == []


def test_damaged_storage_is_503(client, data_dir):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)
    response = client.get("/features")
    assert response.status_code == 503
    assert response.json() == {"detail": "storage unavailable"}


# GET choices


def test_lists_the_screens_of_a_device(client, use_manifest, fake_executable, spawned):
    use_manifest(binary=fake_executable(TWO_DISPLAYS))
    response = client.get(SCREENS, params={"serial": SERIAL})
    assert response.status_code == 200
    assert response.json() == {
        "choices": [
            {"value": "0", "name": "Main screen (1080x2400)"},
            {"value": "2", "name": "Screen 2 (1280x720)"},
        ],
        "value": "0",
    }
    [(args, _kwargs, _process)] = spawned
    assert args[0][1:] == ["--list-displays", f"--serial={SERIAL}"]


def test_fills_in_a_saved_screen_while_the_device_has_it(client, use_manifest, fake_executable):
    use_manifest(binary=fake_executable(TWO_DISPLAYS))
    body = {"serial": SERIAL, "options": {"screen": "2"}}
    assert client.post(MIRROR_RUN, json=body).status_code == 202
    assert client.get(SCREENS, params={"serial": SERIAL}).json()["value"] == "2"
    use_manifest(binary=fake_executable("    --display-id=0    (1080x2400)"))
    assert client.get(SCREENS, params={"serial": SERIAL}).json()["value"] == "0"


def test_device_that_is_not_attached_is_502(client, use_manifest, fake_executable):
    use_manifest(binary=fake_executable("private output", exit_code=1))
    response = client.get(SCREENS, params={"serial": SERIAL})
    assert response.status_code == 502
    assert response.json() == {"detail": "scrcpy displays command failed with exit status 1"}


def test_screens_without_scrcpy_are_503(client, use_manifest, tmp_path):
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.get(SCREENS, params={"serial": SERIAL})
    assert response.status_code == 503
    assert "scrcpy unavailable" in response.json()["detail"]


@pytest.mark.parametrize(
    "path", ["/features/nope/options/screen/choices", "/features/mirror/options/nope/choices"]
)
def test_choices_of_something_unknown_are_404(client, spawned, path):
    response = client.get(path, params={"serial": SERIAL})
    assert response.status_code == 404
    assert "nope" not in response.text
    assert spawned == []


@pytest.mark.parametrize("params", [{}, {"serial": ""}, {"serial": "1A\x002B"}])
def test_choices_need_a_valid_serial(client, spawned, params):
    assert client.get(SCREENS, params=params).status_code == 422
    assert spawned == []


# POST run


def test_runs_mirror_without_waiting(client, use_manifest, fake_executable, spawned):
    binary = fake_executable(sleep=True)
    use_manifest(binary=binary)
    response = client.post(MIRROR_RUN, json={"serial": SERIAL})
    assert response.status_code == 202
    assert response.content == b""
    [(args, _kwargs, process)] = spawned
    assert process.poll() is None
    assert args[0][0] == str(binary.resolve())
    assert f"--serial={SERIAL}" in args[0]
    assert flags(spawned) == MIRROR_FLAGS


def test_runs_dex_with_options(client, use_manifest, fake_executable, spawned):
    use_manifest(binary=fake_executable())
    body = {"serial": SERIAL, "options": {"resolution": "1280x720", "window": "on-top"}}
    assert client.post("/features/dex/run", json=body).status_code == 202
    assert flags(spawned) == [
        "--always-on-top",
        "--display-ime-policy=fallback",
        "--new-display=1280x720/160",
        "--no-vd-destroy-content",
    ]


def test_remembers_the_values_of_one_feature(client, use_manifest, fake_executable):
    use_manifest(binary=fake_executable())
    chosen = {"quality": "low", "audio": "off"}
    client.post(MIRROR_RUN, json={"serial": SERIAL, "options": chosen})
    assert values(client) == {"mirror": MIRROR.complete(chosen), "dex": DEX.complete({})}


def test_ignores_saved_values_that_are_outdated(client, use_manifest, fake_executable, data_dir):
    use_manifest(binary=fake_executable())
    client.post(MIRROR_RUN, json={"serial": SERIAL, "options": {"audio": "off"}})
    with closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute("UPDATE feature_choices SET value = 'x' WHERE option_id = 'quality'")
        connection.execute("INSERT INTO feature_choices VALUES ('mirror', 'gone', 'x')")
        connection.execute("INSERT INTO feature_choices VALUES ('gone', 'audio', 'x')")
        connection.commit()
    assert values(client) == {"mirror": MIRROR.complete({"audio": "off"}), "dex": DEX.complete({})}


def test_starts_even_if_the_values_cannot_be_saved(
    client, use_manifest, fake_executable, data_dir, spawned, caplog
):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN, json={"serial": SERIAL}).status_code == 202
    assert len(spawned) == 1
    assert "could not save the choices of mirror" in caplog.text


@pytest.mark.parametrize(
    "serial", ["192.168.1.2:5555", "adb-X (2)._adb-tls-connect._tcp", "--record=x.mp4"]
)
def test_passes_the_serial_as_one_argument(client, use_manifest, fake_executable, spawned, serial):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN, json={"serial": serial}).status_code == 202
    [(args, _kwargs, _process)] = spawned
    assert f"--serial={serial}" in args[0]
    assert flags(spawned) == MIRROR_FLAGS


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="no-body"),
        pytest.param({}, id="no-serial"),
        pytest.param({"serial": ""}, id="empty-serial"),
        pytest.param({"serial": "1A\x002B"}, id="nul"),
        pytest.param({"serial": 5}, id="not-a-string"),
        pytest.param({"serial": SERIAL, "record": "x.mp4"}, id="unknown-field"),
        pytest.param({"serial": SERIAL, "options": {"screen": 2}}, id="value-not-a-string"),
        pytest.param({"serial": SERIAL, "options": ["--no-audio"]}, id="options-as-list"),
    ],
)
def test_rejects_an_invalid_body(client, use_manifest, fake_executable, spawned, body):
    use_manifest(binary=fake_executable())
    assert client.post(MIRROR_RUN, json=body).status_code == 422
    assert spawned == []


@pytest.mark.parametrize(
    "options",
    [{"secret": "x"}, {"quality": "secret"}, {"screen": "secret"}, {"resolution": "1280x720"}],
)
def test_rejects_values_the_feature_does_not_offer(
    client, use_manifest, fake_executable, spawned, options
):
    use_manifest(binary=fake_executable())
    response = client.post(MIRROR_RUN, json={"serial": SERIAL, "options": options})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert "secret" not in response.text
    assert spawned == []
    assert values(client)["mirror"] == MIRROR.complete({})


def test_unknown_feature_is_404(client, use_manifest, fake_executable, spawned):
    use_manifest(binary=fake_executable())
    response = client.post("/features/nope/run", json={"serial": SERIAL})
    assert response.status_code == 404
    assert response.json() == {"detail": "unknown feature"}
    assert spawned == []


def test_uses_the_adb_of_the_sidecar(client, use_manifest, fake_executable, fake_adb, spawned):
    adb = fake_adb()
    use_manifest(binary=fake_executable(), adb=adb)
    client.post(MIRROR_RUN, json={"serial": SERIAL})
    [(_args, kwargs, _process)] = spawned
    assert kwargs["env"]["ADB"] == str(adb.resolve())


def test_missing_adb_is_503(client, use_manifest, fake_executable, tmp_path, spawned):
    use_manifest(binary=fake_executable(), adb=tmp_path / "missing.exe")
    response = client.post(MIRROR_RUN, json={"serial": SERIAL})
    assert response.status_code == 503
    assert "adb unavailable" in response.json()["detail"]
    assert spawned == []


def test_unstartable_scrcpy_is_503_and_saves_nothing(client, use_manifest, tmp_path):
    binary = tmp_path / "scrcpy.exe"
    binary.write_text("not an executable")
    use_manifest(binary=binary)
    body = {"serial": SERIAL, "options": {"audio": "off"}}
    response = client.post(MIRROR_RUN, json=body)
    assert response.status_code == 503
    assert "could not be started" in response.json()["detail"]
    assert values(client)["mirror"] == MIRROR.complete({})


def test_the_temporary_endpoint_is_gone(client):
    assert client.post("/poc/mirror", json={"serial": SERIAL}).status_code == 404


# Web pages


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_rejects_web_pages(client, use_manifest, fake_executable, spawned, headers):
    use_manifest(binary=fake_executable(TWO_DISPLAYS))
    responses = [
        client.get("/features", headers=headers),
        client.get(SCREENS, params={"serial": SERIAL}, headers=headers),
        client.post(MIRROR_RUN, json={"serial": SERIAL}, headers=headers),
    ]
    assert [response.status_code for response in responses] == [403, 403, 403]
    assert spawned == []


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({"Origin": "http://127.0.0.1:8000"}, id="api-docs-page"),
        pytest.param({"Host": "localhost:8000"}, id="localhost"),
    ],
)
def test_accepts_local_callers(client, use_manifest, fake_executable, spawned, headers):
    use_manifest(binary=fake_executable())
    response = client.post(MIRROR_RUN, json={"serial": SERIAL}, headers=headers)
    assert response.status_code == 202
    assert len(spawned) == 1
