"""The sound of each phone is played once, however many windows are open."""

import asyncio
import json
import sys
import time

import pytest
from fastapi.testclient import TestClient

from descpy_api.domain.errors import ToolUnavailableError
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy import phone_sound as phone_sound_module
from descpy_api.infrastructure.scrcpy import start_queue
from descpy_api.infrastructure.scrcpy.adapter import WAIT_FOR_SERVER, ScrcpyAdapter
from descpy_api.infrastructure.scrcpy.phone_sound import (
    PhoneSound,
    silent_window,
    sound_only,
    wants_phone_sound,
)
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue
from descpy_api.main import app

SERIAL = "1A2B3C4D"
OTHER_SERIAL = "5E6F7A8B"


# Which scrcpy plays the sound of the phone


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, True),
        ({"audio_source": "output"}, True),
        ({"audio_source": "playback"}, True),
        ({"video_source": "display"}, True),
        ({"no_audio": True}, False),
        ({"no_audio_playback": True}, False),
        ({"audio_source": "mic"}, False),
        ({"video_source": "camera"}, False),
        ({"video_source": "camera", "audio_source": "output"}, True),
    ],
)
def test_recognizes_the_sound_of_the_phone(options, expected):
    assert wants_phone_sound(ScrcpyOptions(serial=SERIAL, **options)) is expected


def test_splits_the_sound_from_the_window():
    options = ScrcpyOptions(
        serial=SERIAL, fullscreen=True, audio_codec="opus", audio_buffer=80, require_audio=True
    )
    assert silent_window(options) == ScrcpyOptions(serial=SERIAL, fullscreen=True, no_audio=True)
    assert sound_only(options) == ScrcpyOptions(
        serial=SERIAL,
        no_video=True,
        no_window=True,
        no_control=True,
        audio_codec="opus",
        audio_buffer=80,
        require_audio=True,
    )


# When it plays


class FakePlayer:
    def __init__(self) -> None:
        self.running = True

    def is_running(self) -> bool:
        return self.running

    def stop(self) -> None:
        self.running = False


class Starter:
    """Starts fake players, once `may_start` is set."""

    def __init__(self) -> None:
        self.players: list[FakePlayer] = []
        self.may_start = asyncio.Event()
        self.may_start.set()

    async def __call__(self) -> FakePlayer:
        await self.may_start.wait()
        self.players.append(FakePlayer())
        return self.players[-1]

    @property
    def running(self) -> list[bool]:
        return [player.running for player in self.players]


async def open_window(sound: PhoneSound, start: Starter, serial: str = SERIAL) -> None:
    sound.window_opens(serial)
    await sound.play(serial, start)


@pytest.mark.anyio
async def test_all_windows_of_a_phone_share_one_player():
    sound, start = PhoneSound(), Starter()
    for _ in range(3):
        await open_window(sound, start)
    assert start.running == [True]


@pytest.mark.anyio
async def test_plays_until_the_last_window_closes():
    sound, start = PhoneSound(), Starter()
    await open_window(sound, start)
    await open_window(sound, start)
    sound.window_closed(SERIAL)
    assert start.running == [True]
    sound.window_closed(SERIAL)
    assert start.running == [False]


@pytest.mark.anyio
async def test_plays_again_for_the_next_window():
    sound, start = PhoneSound(), Starter()
    await open_window(sound, start)
    sound.window_closed(SERIAL)
    await open_window(sound, start)
    assert start.running == [False, True]


@pytest.mark.anyio
async def test_windows_opened_at_once_start_one_player():
    sound, start = PhoneSound(), Starter()
    start.may_start.clear()
    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(open_window(sound, start))
        tasks.create_task(open_window(sound, start))
        await asyncio.sleep(0)
        start.may_start.set()
    assert start.running == [True]


@pytest.mark.anyio
async def test_phones_have_players_of_their_own():
    sound, start = PhoneSound(), Starter()
    await open_window(sound, start)
    await open_window(sound, start, OTHER_SERIAL)
    sound.window_closed(SERIAL)
    assert start.running == [False, True]


@pytest.mark.anyio
async def test_does_not_play_without_a_window():
    sound, start = PhoneSound(), Starter()
    sound.window_opens(SERIAL)
    sound.window_closed(SERIAL)
    await sound.play(SERIAL, start)
    assert start.players == []


@pytest.mark.anyio
async def test_stops_a_player_that_started_too_late():
    sound, start = PhoneSound(), Starter()
    start.may_start.clear()
    playing = asyncio.create_task(open_window(sound, start))
    await asyncio.sleep(0)
    sound.window_closed(SERIAL)
    assert not sound.is_wanted(SERIAL)
    start.may_start.set()
    await playing
    assert start.running == [False]


@pytest.mark.anyio
async def test_tries_again_after_a_failed_start(caplog):
    async def fail():
        raise ToolUnavailableError("scrcpy unavailable")

    sound, start = PhoneSound(), Starter()
    await open_window(sound, fail)
    assert "scrcpy unavailable" in caplog.text
    await open_window(sound, start)
    assert start.running == [True]


@pytest.mark.anyio
async def test_replaces_a_player_that_ended_by_itself():
    sound, start = PhoneSound(), Starter()
    await open_window(sound, start)
    start.players[0].running = False
    await open_window(sound, start)
    assert start.running == [False, True]


@pytest.mark.anyio
async def test_stops_all_players_with_the_sidecar():
    sound, start = PhoneSound(), Starter()
    await open_window(sound, start)
    await open_window(sound, start, OTHER_SERIAL)
    sound.stop_all()
    assert start.running == [False, False]
    # The windows stay open, and closing them later must not count below zero.
    sound.window_closed(SERIAL)
    await open_window(sound, start)
    assert start.running == [False, False, True]


@pytest.mark.anyio
async def test_closing_stops_a_player_that_is_just_starting():
    sound, start = PhoneSound(), Starter()
    start.may_start.clear()
    sound.window_opens(SERIAL)
    sound.play_soon(SERIAL, start)
    await asyncio.sleep(0)
    closing = asyncio.create_task(sound.close())
    await asyncio.sleep(0)
    # Cancelling the start instead would lose a process that a thread is starting.
    start.may_start.set()
    await closing
    assert start.running == [False]


@pytest.mark.anyio
async def test_closing_does_not_wait_long_for_a_start(monkeypatch):
    monkeypatch.setattr(phone_sound_module, "CLOSE_SECONDS", 0.01)
    sound, start = PhoneSound(), Starter()
    start.may_start.clear()
    sound.window_opens(SERIAL)
    sound.play_soon(SERIAL, start)
    async with asyncio.timeout(5):
        await sound.close()


# The scrcpy processes


@pytest.fixture
def make_adapter(tmp_path, fake_adb, phone_sound):
    def make(scrcpy):
        manifest = tmp_path / "tools.json"
        tools = {"scrcpy": scrcpy, "adb": fake_adb()}
        manifest.write_text(json.dumps({k: {"path": str(v)} for k, v in tools.items()}))
        runner = ProcessRunner(manifest)
        return ScrcpyAdapter(runner, AdbServer(runner), StartQueue(), phone_sound)

    return make


async def wait_until(is_done) -> None:
    async with asyncio.timeout(10):
        while not is_done():
            await asyncio.sleep(0.01)


WINDOW = ["--no-audio", f"--serial={SERIAL}"]
WAIT_LONG = [sys.executable, "-c", "import time; time.sleep(30)"]
SOUND = ["--no-control", "--no-video", "--no-window", f"--serial={SERIAL}"]


def started(spawned) -> list[list[str]]:
    return [args[0][1:] for args, _kwargs, _process in spawned]


@pytest.fixture
def long_running(spawned):
    """End what a test left running, because `spawned` waits for all processes."""
    yield spawned
    for _args, _kwargs, process in spawned:
        process.kill()


@pytest.mark.anyio
async def test_opens_silent_windows_and_plays_the_sound_once(
    make_adapter, fake_executable, long_running
):
    spawned = long_running
    adapter = make_adapter(fake_executable(run=WAIT_LONG))
    await adapter.launch(ScrcpyOptions(serial=SERIAL))
    await wait_until(lambda: len(spawned) == 2)
    await adapter.launch(ScrcpyOptions(serial=SERIAL, fullscreen=True))
    assert started(spawned) == [WINDOW, SOUND, ["--fullscreen", *WINDOW]]
    # Like every scrcpy that connects, so that it can't hang or stop the server of adb.
    _args, kwargs, _process = spawned[1]
    assert kwargs["env"]["SDL_WINDOWS_DETECT_DEVICE_HOTPLUG"] == "0"
    assert kwargs["env"]["ADB"]


@pytest.mark.anyio
async def test_ends_the_sound_when_the_window_closes(
    make_adapter, fake_executable, spawned, phone_sound
):
    replies = {" ".join(SOUND): {"run": WAIT_LONG}}
    adapter = make_adapter(fake_executable(sleep=True, replies=replies))
    await adapter.launch(ScrcpyOptions(serial=SERIAL))
    await wait_until(lambda: len(spawned) == 2)
    [_window, (_args, _kwargs, player)] = spawned
    assert player.poll() is None
    # The window's script ends by itself after two seconds.
    await wait_until(lambda: player.poll() is not None)
    assert not phone_sound.is_wanted(SERIAL)


@pytest.mark.anyio
async def test_the_sound_waits_for_its_turn(
    make_adapter, fake_executable, long_running, steps, monkeypatch
):
    monkeypatch.setattr(start_queue, "LONGEST_START_SECONDS", 60)
    monkeypatch.setattr(start_queue, "COPY_SECONDS", 0)
    adapter = make_adapter(fake_executable(run=WAIT_LONG))
    await adapter.launch(ScrcpyOptions(serial=SERIAL))
    await wait_until(lambda: len(steps()) == 3)
    assert steps() == [WINDOW, (SERIAL, WAIT_FOR_SERVER), SOUND]


@pytest.mark.anyio
async def test_a_window_that_cannot_start_wants_no_sound(
    make_adapter, tmp_path, spawned, phone_sound
):
    not_a_program = tmp_path / "scrcpy.exe"
    not_a_program.write_bytes(b"")
    not_a_program.chmod(0o755)
    with pytest.raises(ToolUnavailableError):
        await make_adapter(not_a_program).launch(ScrcpyOptions(serial=SERIAL))
    assert not phone_sound.is_wanted(SERIAL)
    assert spawned == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    "options",
    [{"no_audio": True}, {"video_source": "camera", "audio_source": "mic"}],
    ids=["without sound", "microphone"],
)
async def test_other_windows_start_unchanged(
    make_adapter, fake_executable, spawned, phone_sound, options
):
    adapter = make_adapter(fake_executable(sleep=True))
    await adapter.launch(ScrcpyOptions(serial=SERIAL, **options))
    assert not phone_sound.is_wanted(SERIAL)
    [args] = started(spawned)
    assert ("--no-audio" in args) is ("no_audio" in options)


BODIES = {
    "/mirror/run": {"serial": SERIAL},
    "/dex/run": {"serial": SERIAL},
    "/apps/run": {"serial": SERIAL, "package": "com.android.chrome"},
}


def test_mirror_dex_and_apps_share_the_sound(client, use_manifest, fake_executable, long_running):
    spawned = long_running
    apps = {"output": "List of apps:\n * C com.android.chrome"}
    replies = {f"--list-apps --serial={SERIAL}": apps}
    use_manifest(binary=fake_executable(run=WAIT_LONG, replies=replies))
    for url, body in BODIES.items():
        assert client.post(url, json=body).status_code == 202
    deadline = time.monotonic() + 10
    while SOUND not in started(spawned):
        assert time.monotonic() < deadline
        time.sleep(0.01)
    assert started(spawned).count(SOUND) == 1
    windows = [args for args in started(spawned) if args != SOUND]
    assert [("--no-audio" in args) for args in windows if "--list-apps" not in args] == [True] * 3


def test_stopping_the_api_ends_the_sound(use_manifest, fake_executable, long_running):
    spawned = long_running
    use_manifest(binary=fake_executable(run=WAIT_LONG))
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        client.post("/mirror/run", json={"serial": SERIAL})
        deadline = time.monotonic() + 10
        while SOUND not in started(spawned):
            assert time.monotonic() < deadline
            time.sleep(0.01)
        window, player = (process for _args, _kwargs, process in spawned)
        assert player.poll() is None
    assert window.poll() is None
    player.wait(timeout=5)
