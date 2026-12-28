"""What a phone says about its recorders and its media sessions."""

import logging

import pytest
from fake_adb_server import client_of

from descpy_api.domain.audio.entities import MediaButton, NowPlaying
from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.adb.media_session import (
    MAX_TRACK_LENGTH,
    SESSIONS_COMMAND,
    AdbMediaControl,
    parse_now_playing,
)
from descpy_api.infrastructure.adb.recordings import (
    RECORDINGS_COMMAND,
    has_sound_capture,
    records_phone_sound,
)

SERIAL = "1A2B3C4D"
ALL = frozenset(MediaButton)

# From an emulator with Android 16, shortened.
RECORDINGS = """\
RecordActivityMonitor dump time: 11:42:35 PM
riid 111; active? true
  no config


Events log: recording activity received by AudioService
12-28 23:42:30:320 rec update riid:111 uid:2000 session:105 src:REMOTE_SUBMIX not silenced \
pack:com.android.shell
"""
CHROME = "com.android.chrome/Chrome/2 (userId=0)"
TRACK = "Tone One, The Sines, Basic"


def sessions(
    button=CHROME,
    description=TRACK,
    state="PLAYING(3)",
    actions=334,
    in_call="false",
    playback=None,
    metadata=None,
):
    playback = playback or (
        f"PlaybackState {{state={state}, position=23989, buffered position=0, speed=1.0, "
        f"updated=422677, actions={actions}, custom actions=[], active item id=-1, error=null}}"
    )
    metadata = metadata or f"size=4, description={description}"
    return f"""\
MEDIA SESSION SERVICE (dumpsys media_session)

6 sessions listeners.
Global priority session is com.android.server.telecom/HeadsetMediaButton/1 (userId=0)
  HeadsetMediaButton com.android.server.telecom/HeadsetMediaButton/1 (userId=0)
    package=com.android.server.telecom
    active={in_call}
    state=null
    metadata: null
    queueTitle=null, size=0
User Records:
Record for full_user=0
  Last MediaButtonReceiver: null
  Media button session is {button}
  Sessions Stack - have 2 sessions:
    Other org.example.other/Other/7 (userId=0)
      ownerPid=1, ownerUid=2, userId=0
      package=org.example.other
      active=true
      state=null
      metadata: null
      queueTitle=null, size=0
    Chrome {CHROME}
      ownerPid=4505, ownerUid=10150, userId=0
      package=com.android.chrome
      launchIntent=null
      active=true
      state={playback}
      audioAttrs=AudioAttributes: usage=USAGE_MEDIA content=CONTENT_TYPE_UNKNOWN
      metadata: {metadata}
      queueTitle=null, size=0
Audio playback (lastly played comes first)
"""


# Recorders


def test_recognizes_that_scrcpy_captures_the_sound():
    assert has_sound_capture(RECORDINGS)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("active? true", "active? false"),
        ("src:REMOTE_SUBMIX", "src:MIC"),
        ("uid:2000", "uid:10150"),
        ("riid 111;", "riid 112;"),
    ],
    ids=["ended", "microphone", "other-program", "other-recorder"],
)
def test_other_recorders_do_not_count(old, new):
    assert not has_sound_capture(RECORDINGS.replace(old, new))


@pytest.mark.anyio
async def test_asks_the_phone_for_its_recorders(fake_adb, adb_server):
    server = client_of(fake_adb())
    adb_server.shells[SERIAL, RECORDINGS_COMMAND] = {"output": RECORDINGS}
    assert await records_phone_sound(server, SERIAL)
    assert not await records_phone_sound(server, "5E6F7A8B")


# What plays


def test_reads_what_plays():
    assert parse_now_playing(sessions()) == NowPlaying(
        "com.android.chrome", TRACK, True, frozenset({MediaButton.PLAY_PAUSE})
    )


@pytest.mark.parametrize(
    ("state", "is_playing"),
    [("3", True), ("PLAYING(3)", True), ("BUFFERING(6)", True), ("2", False), ("PAUSED(2)", False)]
    + [("STOPPED(1)", False), ("NONE(0)", None), ("7", None)],
)
def test_reads_the_state_of_old_and_new_versions(state, is_playing):
    assert parse_now_playing(sessions(state=state)).is_playing is is_playing


@pytest.mark.parametrize(
    ("actions", "buttons"),
    [
        (0, ALL),
        (16 | 32 | 512, ALL),
        (4 | 32, {MediaButton.PLAY_PAUSE, MediaButton.NEXT}),
        (2, {MediaButton.PLAY_PAUSE}),
        (16, {MediaButton.PREVIOUS}),
        (256, set()),
    ],
)
def test_reads_the_supported_buttons(actions, buttons):
    assert parse_now_playing(sessions(actions=actions)).buttons == buttons


def test_an_app_without_a_state_may_support_every_button():
    now_playing = parse_now_playing(sessions(playback="null"))
    assert (now_playing.is_playing, now_playing.buttons) == (None, ALL)


@pytest.mark.parametrize(
    ("description", "track"),
    [
        ("Tone One, null, null", "Tone One"),
        ("null, null, null", None),
        ("Hello, World, The Sines, null", "Hello, World, The Sines"),
        ("Two\n      lines\tand\x07 more, null, null", "Two lines and more"),
        ("Dấu, 音楽 🎵, null", "Dấu, 音楽 🎵"),
        ("x" * 1000, "x" * MAX_TRACK_LENGTH),
        ("package=evil\n      package=evil, null, null", "package=evil package=evil"),
    ],
    ids=["title", "nothing", "comma", "control", "unicode", "long", "like-a-field"],
)
def test_reads_any_track(description, track):
    now_playing = parse_now_playing(sessions(description=description))
    assert (now_playing.package, now_playing.track) == ("com.android.chrome", track)


def test_an_app_can_play_without_naming_the_track():
    assert parse_now_playing(sessions(metadata="null")).track is None


@pytest.mark.parametrize(
    "output", [sessions(button="null"), sessions(in_call="true")], ids=["no-app", "phone-call"]
)
def test_nothing_plays(output):
    assert parse_now_playing(output) is None


def test_reads_windows_line_ends():
    assert parse_now_playing(sessions().replace("\n", "\r\n")).track == TRACK


@pytest.mark.parametrize(
    "output",
    [
        "",
        "Can't find service: media_session",
        sessions(button="com.example/Gone/9 (userId=0)"),
        sessions().split("      queueTitle=")[0].replace("queueTitle", "title"),
        sessions().replace("package=com.android.chrome", "pkg=com.android.chrome"),
    ],
    ids=["empty", "no-service", "unknown-session", "cut-off", "no-package"],
)
def test_an_unknown_format_is_an_error_without_the_track(output):
    with pytest.raises(ToolExecutionError) as error:
        parse_now_playing(output)
    assert "Tone" not in str(error.value)


def test_the_track_is_not_part_of_the_text_of_the_object():
    assert "Tone" not in repr(parse_now_playing(sessions()))


@pytest.mark.anyio
async def test_reading_does_not_log_the_track(fake_adb, adb_server, caplog):
    caplog.set_level(logging.DEBUG)
    media = AdbMediaControl(client_of(fake_adb()))
    adb_server.shells[SERIAL, SESSIONS_COMMAND] = {"output": sessions()}
    assert (await media.read_now_playing(SERIAL)).track == TRACK
    broken = sessions().replace("queueTitle", "title")
    adb_server.shells[SERIAL, SESSIONS_COMMAND] = {"output": broken}
    with pytest.raises(ToolExecutionError):
        await media.read_now_playing(SERIAL)
    assert "Tone" not in caplog.text


# Buttons


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("button", "word"),
    [
        (MediaButton.PREVIOUS, "previous"),
        (MediaButton.PLAY_PAUSE, "play-pause"),
        (MediaButton.NEXT, "next"),
    ],
)
async def test_presses_a_button_once(fake_adb, adb_server, button, word):
    command = f"cmd media_session dispatch {word}"
    adb_server.shells[SERIAL, command] = {"output": ""}
    await AdbMediaControl(client_of(fake_adb())).press(SERIAL, button)
    assert adb_server.shell_calls == [(SERIAL, command)]


@pytest.mark.anyio
async def test_does_not_repeat_a_press_after_the_connection_broke(fake_adb, adb_server):
    asked = []

    def stop(serial, command):
        asked.append((serial, command))
        adb_server.stop()

    adb_server.on_shell = stop
    media = AdbMediaControl(client_of(fake_adb(start={"run": adb_server.start_command})))
    with pytest.raises(ToolExecutionError):
        await media.press(SERIAL, MediaButton.NEXT)
    assert len(asked) == 1
