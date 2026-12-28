"""HTTP API tests for `/audio/*`. `test_shutdown.py` covers the event stream."""

import sys
import time

import pytest
from web_pages import WEB_PAGE_HEADERS

from descpy_api.domain.audio.entities import EndReason, SoundState
from descpy_api.infrastructure.adb.recordings import RECORDINGS_COMMAND
from descpy_api.infrastructure.scrcpy import phone_sound as phone_sound_module

SERIAL = "1A2B3C4D"
SOUND = ["--no-control", "--no-video", "--no-window", "--require-audio", f"--serial={SERIAL}"]
HEARD = "riid 7; active? true\nrec update riid:7 uid:2000 session:1 src:REMOTE_SUBMIX"
NEXT = "cmd media_session dispatch next"
BODIES = {
    "/audio/start": {"serial": SERIAL},
    "/audio/stop": {"serial": SERIAL},
    "/audio/button": {"serial": SERIAL, "button": "next"},
}
WAIT_LONG = "import time; time.sleep(30)"


@pytest.fixture(autouse=True)
def listen_often(monkeypatch):
    monkeypatch.setattr(phone_sound_module, "LISTEN_SECONDS", 0.01)


@pytest.fixture
def use_phone(use_manifest, fake_adb, fake_executable, adb_server, spawned):
    """Attach a phone with the given version reply, and use the given fake scrcpy."""

    def apply(android="34\n14", heard=True, **scrcpy):
        adb = fake_adb(androids={SERIAL: {"output": android}})
        if heard:
            adb_server.shells[SERIAL, RECORDINGS_COMMAND] = {"output": HEARD}
        adb_server.shells[SERIAL, NEXT] = {"output": ""}
        use_manifest(binary=fake_executable(**scrcpy), adb=adb)

    yield apply
    for _args, _kwargs, process in spawned:
        process.kill()


@pytest.fixture
def run_long():
    """The options for a scrcpy that keeps running."""
    return {"run": [sys.executable, "-c", WAIT_LONG]}


def started(spawned):
    return [args[0][1:] for args, _kwargs, _process in spawned]


def wait_for(phone_sound, state):
    deadline = time.monotonic() + 10
    while phone_sound.status(SERIAL).state is not state:
        assert time.monotonic() < deadline, phone_sound.status(SERIAL)
        time.sleep(0.01)
    return phone_sound.status(SERIAL)


def post(client, url, **changes):
    return client.post(url, json={**BODIES[url], **changes})


def test_starts_and_stops_one_scrcpy_without_a_window(
    client, use_phone, run_long, spawned, phone_sound
):
    use_phone(**run_long)
    response = post(client, "/audio/start")
    assert (response.status_code, response.content) == (202, b"")
    wait_for(phone_sound, SoundState.PLAYING)
    assert post(client, "/audio/start").status_code == 202
    assert started(spawned) == [SOUND]
    response = post(client, "/audio/stop")
    assert (response.status_code, response.content) == (204, b"")
    [(_args, _kwargs, process)] = spawned
    process.wait(timeout=10)
    assert phone_sound.status(SERIAL).state is SoundState.OFF


def test_stop_is_harmless_while_it_is_off(client, spawned):
    assert post(client, "/audio/stop").status_code == 204
    assert spawned == []


@pytest.mark.parametrize(
    ("android", "exit_code", "reason"),
    [
        ("34\n14", 1, EndReason.COULD_NOT_START),
        ("30\n11", 1, EndReason.UNLOCK_PHONE),
        ("34\n14", 2, EndReason.DISCONNECTED),
    ],
)
def test_reports_a_scrcpy_that_ends(client, use_phone, phone_sound, android, exit_code, reason):
    use_phone(android=android, heard=False, exit_code=exit_code)
    assert post(client, "/audio/start").status_code == 202
    assert wait_for(phone_sound, SoundState.ENDED).reason is reason


def test_shares_the_scrcpy_of_a_window(client, use_phone, run_long, spawned, phone_sound):
    use_phone(**run_long)
    assert client.post("/mirror/run", json={"serial": SERIAL}).status_code == 202
    assert post(client, "/audio/start").status_code == 202
    wait_for(phone_sound, SoundState.PLAYING)
    assert started(spawned).count(SOUND) == 1
    assert post(client, "/audio/stop").status_code == 204
    status = phone_sound.status(SERIAL)
    assert (status.state, status.window_plays) == (SoundState.OFF, True)
    [player] = [process for args, _kwargs, process in spawned if args[0][1:] == SOUND]
    assert player.poll() is None


def test_refuses_an_old_phone(client, use_phone, spawned):
    use_phone(android="29\n10")
    response = post(client, "/audio/start")
    assert response.status_code == 409
    assert response.json() == {
        "detail": "Audio needs Android 11 or later. This phone has Android 10."
    }
    assert spawned == []


def test_a_phone_that_is_not_attached_returns_502(client, use_phone, adb_server, phone_sound):
    use_phone()
    adb_server.missing.add(SERIAL)
    response = post(client, "/audio/start")
    assert response.status_code == 502
    assert response.json()["detail"].startswith("The phone didn't answer.")
    assert phone_sound.status(SERIAL).state is SoundState.OFF


def test_a_missing_scrcpy_returns_503(client, use_manifest, fake_adb, tmp_path, phone_sound):
    adb = fake_adb(androids={SERIAL: {"output": "34\n14"}})
    use_manifest(binary=tmp_path / "missing", adb=adb)
    assert post(client, "/audio/start").status_code == 503
    assert phone_sound.status(SERIAL).state is SoundState.OFF


def test_presses_a_button_only_while_the_sound_is_on(
    client, use_phone, run_long, adb_server, phone_sound
):
    use_phone(**run_long)
    assert post(client, "/audio/button").status_code == 409
    post(client, "/audio/start")
    wait_for(phone_sound, SoundState.PLAYING)
    response = post(client, "/audio/button")
    assert (response.status_code, response.content) == (204, b"")
    assert adb_server.shell_calls.count((SERIAL, NEXT)) == 1
    # The phone doesn't know this one.
    response = post(client, "/audio/button", button="previous")
    assert response.status_code == 502
    assert response.json()["detail"].startswith("The button press may not have reached")
    assert phone_sound.status(SERIAL).state is SoundState.PLAYING


@pytest.mark.parametrize(
    ("url", "changes"),
    [
        *((url, {"extra": 1}) for url in BODIES),
        *((url, {"serial": "a\x00b"}) for url in BODIES),
        ("/audio/start", {"options": ["--record=x.mp4"]}),
        ("/audio/button", {"button": "KEYCODE_POWER"}),
        ("/audio/button", {"button": "next; reboot"}),
        ("/audio/button", {"button": 26}),
    ],
)
def test_accepts_only_a_device_and_a_known_button(client, spawned, adb_server, url, changes):
    assert post(client, url, **changes).status_code == 422
    assert spawned == []
    assert adb_server.requests == []


@pytest.mark.parametrize("headers", WEB_PAGE_HEADERS)
def test_rejects_web_pages(client, spawned, adb_server, headers):
    for url, body in BODIES.items():
        assert client.post(url, json=body, headers=headers).status_code == 403
    assert client.get(f"/devices/{SERIAL}/audio/events", headers=headers).status_code == 403
    assert spawned == []
    assert adb_server.requests == []
