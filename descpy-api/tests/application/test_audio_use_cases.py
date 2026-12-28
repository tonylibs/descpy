"""Audio use cases with fakes: no FastAPI, tools or phone."""

import asyncio
import threading

import pytest

from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.audio import follow_audio
from descpy_api.application.audio.follow_audio import FollowAudio
from descpy_api.application.audio.press_media_button import PressMediaButton
from descpy_api.application.audio.start_audio import StartAudio
from descpy_api.application.audio.stop_audio import StopAudio
from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.audio.entities import (
    AudioUpdate,
    EndReason,
    MediaButton,
    NowPlaying,
    SoundState,
    SoundStatus,
)
from descpy_api.domain.devices.entities import AndroidVersion
from descpy_api.domain.errors import (
    AudioOffError,
    ToolExecutionError,
    ToolUnavailableError,
    UnsupportedDeviceError,
)

SERIAL = "1A2B3C4D"
MUSIC = NowPlaying("org.example.music", "Tone One", True)
OFF = SoundStatus()
PLAYING = SoundStatus(SoundState.PLAYING)

pytestmark = pytest.mark.anyio


class FakeSound:
    """The sound of the phone, which tells its followers in another thread, as the real one."""

    def __init__(self, status=OFF) -> None:
        self.current = status
        self.followers = []
        self.started = []

    async def turn_sound_on(self, serial, if_it_fails):
        self.started.append((serial, if_it_fails))

    def turn_off(self, serial):
        self.change(SoundStatus())

    def status(self, serial):
        return self.current

    def follow(self, serial, on_change):
        self.followers.append(on_change)
        return lambda: self.followers.remove(on_change)

    def change(self, status):
        self.current = status
        for on_change in self.followers:
            thread = threading.Thread(target=on_change)
            thread.start()
            thread.join()


class FakeMedia:
    def __init__(self, now_playing=MUSIC) -> None:
        self.now_playing = now_playing
        self.error = None
        self.reads = 0
        self.presses = []

    async def read_now_playing(self, serial):
        self.reads += 1
        if self.error:
            raise self.error
        return self.now_playing

    async def press(self, serial, button):
        self.presses.append((serial, button))
        if self.error:
            raise self.error


class FakeApps:
    """Both the lister and what is known."""

    def __init__(self) -> None:
        self.known = {}
        self.listed = {MUSIC.package: DeviceApp("Example Music", MUSIC.package, AppKind.USER)}
        self.error = None
        self.lists = 0
        self.may_list = asyncio.Event()
        self.may_list.set()

    async def list_apps(self, serial):
        self.lists += 1
        await self.may_list.wait()
        if self.error:
            raise self.error
        return list(self.listed.values())

    def replace(self, serial, apps):
        self.known = {app.package: app for app in apps}

    def find(self, serial, package):
        return self.known.get(package)


class FakeVersions:
    def __init__(self, release="14", api_level=34, error=None) -> None:
        self.android = AndroidVersion(release, api_level)
        self.error = error

    async def read_android_version(self, serial):
        if self.error:
            raise self.error
        return self.android


# Start and stop


@pytest.mark.parametrize(
    ("release", "api_level", "reason"),
    [("11", 30, EndReason.UNLOCK_PHONE), ("12", 31, EndReason.COULD_NOT_START)],
)
async def test_starts_and_knows_what_a_failure_would_mean(release, api_level, reason):
    sound = FakeSound()
    await StartAudio(FakeVersions(release, api_level), sound).execute(SERIAL)
    assert sound.started == [(SERIAL, reason)]


async def test_refuses_a_phone_that_is_too_old():
    sound = FakeSound()
    with pytest.raises(UnsupportedDeviceError) as error:
        await StartAudio(FakeVersions("10", 29), sound).execute(SERIAL)
    assert str(error.value) == "Audio needs Android 11 or later. This phone has Android 10."
    assert sound.started == []


async def test_a_phone_that_does_not_answer_starts_nothing():
    sound = FakeSound()
    versions = FakeVersions(error=ToolExecutionError("adb Android version command failed"))
    with pytest.raises(ToolExecutionError, match="^The phone didn't answer"):
        await StartAudio(versions, sound).execute(SERIAL)
    assert sound.started == []


async def test_stops():
    sound = FakeSound(PLAYING)
    StopAudio(sound).execute(SERIAL)
    assert sound.current == SoundStatus()


# Media buttons


async def test_presses_a_button():
    media = FakeMedia()
    await PressMediaButton(FakeSound(PLAYING), media).execute(SERIAL, MediaButton.NEXT)
    assert media.presses == [(SERIAL, MediaButton.NEXT)]


@pytest.mark.parametrize(
    "state", [state for state in SoundState if state is not SoundState.PLAYING]
)
async def test_presses_nothing_while_the_sound_is_not_on(state):
    media = FakeMedia()
    with pytest.raises(AudioOffError):
        await PressMediaButton(FakeSound(SoundStatus(state)), media).execute(
            SERIAL, MediaButton.NEXT
        )
    assert media.presses == []


async def test_a_failed_press_is_not_repeated_and_leaves_the_sound_on():
    sound, media = FakeSound(PLAYING), FakeMedia()
    media.error = ToolExecutionError("adb media button command timed out")
    with pytest.raises(ToolExecutionError, match="^The button press may not have reached"):
        await PressMediaButton(sound, media).execute(SERIAL, MediaButton.NEXT)
    assert len(media.presses) == 1
    assert sound.current == PLAYING


async def test_a_missing_adb_stays_a_missing_tool():
    media = FakeMedia()
    media.error = ToolUnavailableError("adb unavailable")
    with pytest.raises(ToolUnavailableError, match="^adb unavailable$"):
        await PressMediaButton(FakeSound(PLAYING), media).execute(SERIAL, MediaButton.NEXT)


# Following


class Phone:
    def __init__(self) -> None:
        self.sound = FakeSound()
        self.media = FakeMedia()
        self.apps = FakeApps()
        self.feeds = []

    def follow(self):
        list_apps = ListApps(self.apps, self.apps)
        follow = FollowAudio(self.sound, self.media, self.apps, list_apps)
        feed = follow.execute(SERIAL)
        self.feeds.append(feed)
        return feed


@pytest.fixture
async def phone(monkeypatch):
    monkeypatch.setattr(follow_audio, "POLL_SECONDS", 0.005)
    phone = Phone()
    yield phone
    for feed in phone.feeds:
        feed.close()


async def next_that(feed, is_expected) -> AudioUpdate:
    async with asyncio.timeout(5):
        while not is_expected(update := await feed.next()):
            pass
        return update


async def test_starts_with_the_current_state(phone):
    phone.sound.current = SoundStatus(SoundState.ENDED, EndReason.DISCONNECTED)
    assert await phone.follow().next() == AudioUpdate(phone.sound.current)


async def test_reports_each_change_of_the_sound(phone):
    feed = phone.follow()
    assert (await feed.next()).status == SoundStatus()
    for status in (
        SoundStatus(SoundState.CONNECTING),
        SoundStatus(SoundState.CONNECTING, window_plays=True),
        SoundStatus(SoundState.ENDED, EndReason.COULD_NOT_START),
    ):
        phone.sound.change(status)
        assert await feed.next() == AudioUpdate(status)


async def test_reports_what_plays_with_the_name_of_the_app(phone):
    phone.sound.current = PLAYING
    feed = phone.follow()
    update = await next_that(feed, lambda update: update.app)
    assert update == AudioUpdate(PLAYING, MUSIC, "Example Music")
    paused = NowPlaying(MUSIC.package, "Tone Two", False)
    phone.media.now_playing = paused
    assert await next_that(feed, lambda _update: True) == AudioUpdate(
        PLAYING, paused, "Example Music"
    )
    assert phone.apps.lists == 1


async def test_shows_the_track_while_the_apps_are_listed(phone):
    phone.sound.current = PLAYING
    phone.apps.may_list.clear()
    feed = phone.follow()
    update = await next_that(feed, lambda update: update.now_playing)
    assert update.app is None
    phone.apps.may_list.set()
    assert (await next_that(feed, lambda update: update.app)).app == "Example Music"


@pytest.mark.parametrize("fails", [True, False], ids=["not-listed", "not-in-the-list"])
async def test_uses_the_package_if_the_name_cannot_be_found(phone, fails):
    phone.sound.current = PLAYING
    phone.apps.listed = {}
    phone.apps.error = ToolExecutionError("scrcpy apps command failed") if fails else None
    update = await next_that(phone.follow(), lambda update: update.app)
    assert update.app == MUSIC.package
    assert phone.apps.lists == 1


async def test_nothing_plays(phone):
    phone.sound.current = PLAYING
    phone.media.now_playing = None
    feed = phone.follow()
    assert await feed.next() == AudioUpdate(PLAYING)
    phone.media.now_playing = MUSIC
    assert (await feed.next()).now_playing == MUSIC


async def test_hides_what_plays_while_it_cannot_be_read(phone, caplog):
    phone.sound.current = PLAYING
    feed = phone.follow()
    await next_that(feed, lambda update: update.app)
    phone.media.error = ToolExecutionError("adb media session output could not be parsed")
    assert await feed.next() == AudioUpdate(PLAYING)
    reads = phone.media.reads
    while phone.media.reads < reads + 3:
        await asyncio.sleep(0.001)
    # Not once a second.
    assert caplog.text.count("could not read what plays") == 1
    assert MUSIC.track not in caplog.text
    phone.media.error = None
    assert (await feed.next()).now_playing == MUSIC


async def test_asks_only_while_the_sound_plays_and_someone_follows(phone):
    feed = phone.follow()
    await feed.next()
    await asyncio.sleep(0.03)
    assert phone.media.reads == 0
    phone.sound.change(PLAYING)
    await next_that(feed, lambda update: update.now_playing)
    phone.sound.change(SoundStatus())
    assert await feed.next() == AudioUpdate(SoundStatus())
    reads = phone.media.reads
    await asyncio.sleep(0.03)
    assert phone.media.reads == reads
    phone.sound.change(PLAYING)
    await next_that(feed, lambda update: update.now_playing)
    feed.close()
    reads = phone.media.reads
    await asyncio.sleep(0.03)
    assert phone.media.reads == reads
    assert phone.sound.followers == []


async def test_does_not_show_an_old_track_when_the_sound_is_turned_on_again(phone):
    phone.sound.current = PLAYING
    feed = phone.follow()
    await next_that(feed, lambda update: update.app)
    phone.sound.change(SoundStatus())
    await feed.next()
    await asyncio.sleep(0.01)
    phone.media.now_playing = None
    phone.sound.change(PLAYING)
    assert await feed.next() == AudioUpdate(PLAYING)


async def test_closing_ends_a_waiting_next(phone):
    feed = phone.follow()
    await feed.next()
    waiting = asyncio.create_task(feed.next())
    await asyncio.sleep(0)
    feed.close()
    feed.close()
    async with asyncio.timeout(5):
        assert await waiting is None
