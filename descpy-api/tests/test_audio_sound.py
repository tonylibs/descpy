"""Audio shares the player of a phone with its windows, and reports what happens to it."""

import asyncio

import pytest
from fake_players import Starter

from descpy_api.domain.audio.entities import EndReason, SoundState, SoundStatus
from descpy_api.domain.errors import ToolUnavailableError
from descpy_api.infrastructure.scrcpy import phone_sound as phone_sound_module
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound

SERIAL = "1A2B3C4D"
OTHER_SERIAL = "5E6F7A8B"
OFF = SoundStatus()
CONNECTING = SoundStatus(SoundState.CONNECTING)
PLAYING = SoundStatus(SoundState.PLAYING)

pytestmark = pytest.mark.anyio


def ended(reason: EndReason, *, window_plays: bool = False) -> SoundStatus:
    return SoundStatus(SoundState.ENDED, reason, window_plays)


@pytest.fixture(autouse=True)
def listen_often(monkeypatch):
    monkeypatch.setattr(phone_sound_module, "LISTEN_SECONDS", 0.001)


@pytest.fixture
async def sound():
    sound = PhoneSound()
    yield sound
    await sound.close()


def turn_on(sound, start, serial=SERIAL, if_it_fails=EndReason.COULD_NOT_START):
    sound.turn_on(serial, start, if_it_fails)


async def wait_for(sound, state, serial=SERIAL):
    async with asyncio.timeout(5):
        while sound.status(serial).state is not state:
            await asyncio.sleep(0.001)


async def settle():
    """Let everything run that can run now."""
    for _ in range(20):
        await asyncio.sleep(0.001)


async def play(sound, start, **options):
    turn_on(sound, start, **options)
    await wait_for(sound, SoundState.PLAYING, options.get("serial", SERIAL))


async def open_window(sound, start):
    sound.window_opens(SERIAL)
    await sound.play(SERIAL, start)


# On and off


async def test_plays_without_a_window_until_turned_off(sound):
    start = Starter()
    assert sound.status(SERIAL) == OFF
    turn_on(sound, start)
    assert sound.status(SERIAL) == CONNECTING
    await wait_for(sound, SoundState.PLAYING)
    assert start.running == [True]
    sound.turn_off(SERIAL)
    assert sound.status(SERIAL) == OFF
    assert start.running == [False]


async def test_turning_it_on_twice_starts_one_player(sound):
    start = Starter()
    turn_on(sound, start)
    turn_on(sound, start)
    await wait_for(sound, SoundState.PLAYING)
    turn_on(sound, start)
    await settle()
    assert start.running == [True]


async def test_phones_are_independent(sound):
    start = Starter()
    await play(sound, start)
    await play(sound, start, serial=OTHER_SERIAL)
    sound.turn_off(SERIAL)
    assert start.running == [False, True]
    assert sound.status(OTHER_SERIAL) == PLAYING


async def test_is_not_playing_before_it_is_heard(sound):
    start = Starter(heard=False)
    turn_on(sound, start)
    await settle()
    assert sound.status(SERIAL) == CONNECTING
    start.players[0].heard = True
    await wait_for(sound, SoundState.PLAYING)


async def test_a_phone_that_does_not_tell_plays_after_a_while(sound, monkeypatch):
    monkeypatch.setattr(phone_sound_module, "SILENT_START_SECONDS", 0.05)
    start = Starter(heard=False)
    await play(sound, start)
    assert start.running == [True]


# Turning it off while connecting


async def test_can_be_turned_off_before_the_player_starts(sound):
    start = Starter()
    start.may_start.clear()
    turn_on(sound, start)
    await settle()
    sound.turn_off(SERIAL)
    assert sound.status(SERIAL) == OFF
    start.may_start.set()
    await settle()
    assert start.running == [False]
    assert sound.status(SERIAL) == OFF


async def test_can_be_turned_off_before_it_is_heard(sound):
    start = Starter(heard=False)
    turn_on(sound, start)
    await settle()
    sound.turn_off(SERIAL)
    assert start.running == [False]
    await settle()
    assert sound.status(SERIAL) == OFF


async def test_off_and_on_again_while_starting_uses_the_same_start(sound):
    start = Starter()
    start.may_start.clear()
    turn_on(sound, start)
    await settle()
    sound.turn_off(SERIAL)
    turn_on(sound, start)
    start.may_start.set()
    await wait_for(sound, SoundState.PLAYING)
    assert start.running == [True]


async def test_starts_again_if_a_start_was_given_up_too_early(sound):
    """The start saw that nobody wanted the sound, and then the user turned it on again."""
    start = Starter()
    is_given_up, may_return = asyncio.Event(), asyncio.Event()

    async def give_up_once():
        if is_given_up.is_set():
            return await start()
        is_given_up.set()
        await may_return.wait()
        return None

    turn_on(sound, give_up_once)
    await is_given_up.wait()
    sound.turn_off(SERIAL)
    turn_on(sound, give_up_once)
    may_return.set()
    await wait_for(sound, SoundState.PLAYING)
    assert start.running == [True]


# Failures


@pytest.mark.parametrize("reason", [EndReason.COULD_NOT_START, EndReason.UNLOCK_PHONE])
async def test_a_player_that_cannot_start_ends_audio(sound, reason):
    async def fail():
        raise ToolUnavailableError("scrcpy unavailable")

    turn_on(sound, fail, if_it_fails=reason)
    await wait_for(sound, SoundState.ENDED)
    assert sound.status(SERIAL) == ended(reason)
    await play(sound, Starter())
    assert sound.status(SERIAL) == PLAYING


@pytest.mark.parametrize("reason", [EndReason.COULD_NOT_START, EndReason.UNLOCK_PHONE])
async def test_a_phone_that_refuses_never_counts_as_playing(sound, reason):
    seen = []
    sound.follow(SERIAL, lambda: seen.append(True))
    start = Starter(heard=False)
    turn_on(sound, start, if_it_fails=reason)
    await settle()
    start.players[0].end(1)
    sound.player_ended(SERIAL)
    assert sound.status(SERIAL) == ended(reason)
    # Connecting and ended.
    assert len(seen) == 2


async def test_a_player_can_end_before_it_is_known(sound):
    start = Starter()

    async def end_at_once():
        player = await start()
        player.end(1)
        sound.player_ended(SERIAL)
        return player

    turn_on(sound, end_at_once)
    await settle()
    assert sound.status(SERIAL) == ended(EndReason.COULD_NOT_START)
    assert len(start.players) == 1


@pytest.mark.parametrize(
    ("exit_code", "reason"),
    [(2, EndReason.DISCONNECTED), (1, EndReason.STOPPED), (0, EndReason.STOPPED)],
)
async def test_says_why_the_sound_ended_and_does_not_restart(sound, exit_code, reason):
    start = Starter()
    await play(sound, start)
    start.players[0].end(exit_code)
    sound.player_ended(SERIAL)
    assert sound.status(SERIAL) == ended(reason)
    await settle()
    assert start.running == [False]


async def test_a_disconnect_while_connecting_is_a_disconnect(sound):
    start = Starter(heard=False)
    turn_on(sound, start)
    await settle()
    start.players[0].end(2)
    sound.player_ended(SERIAL)
    assert sound.status(SERIAL) == ended(EndReason.DISCONNECTED)


async def test_turning_it_off_forgets_the_reason(sound):
    start = Starter()
    await play(sound, start)
    start.players[0].end(2)
    sound.player_ended(SERIAL)
    sound.turn_off(SERIAL)
    assert sound.status(SERIAL) == OFF


async def test_turning_it_on_replaces_a_player_whose_end_is_not_reported_yet(sound):
    start = Starter()
    await open_window(sound, start)
    start.players[0].end(1)
    turn_on(sound, start)
    sound.player_ended(SERIAL)
    await wait_for(sound, SoundState.PLAYING)
    assert start.running == [False, True]


# Together with windows


async def test_takes_over_the_player_of_a_window(sound):
    start = Starter()
    await open_window(sound, start)
    assert sound.status(SERIAL) == SoundStatus(window_plays=True)
    await play(sound, start)
    sound.window_closed(SERIAL)
    assert sound.status(SERIAL) == PLAYING
    assert start.running == [True]
    sound.turn_off(SERIAL)
    assert start.running == [False]


async def test_a_window_uses_the_player_of_audio(sound):
    start = Starter()
    await play(sound, start)
    await open_window(sound, start)
    assert start.running == [True]
    sound.turn_off(SERIAL)
    assert sound.status(SERIAL) == SoundStatus(window_plays=True)
    assert start.running == [True]
    sound.window_closed(SERIAL)
    assert start.running == [False]
    assert sound.status(SERIAL) == OFF


async def test_turned_on_while_a_window_starts_the_player(sound):
    start = Starter()
    start.may_start.clear()
    opening = asyncio.create_task(open_window(sound, start))
    await settle()
    turn_on(sound, start)
    await settle()
    start.may_start.set()
    await opening
    assert sound.status(SERIAL) == SoundStatus(SoundState.PLAYING, window_plays=True)
    assert start.running == [True]


async def test_plays_at_once_if_it_was_heard_before(sound):
    start = Starter()
    await play(sound, start)
    await open_window(sound, start)
    sound.turn_off(SERIAL)
    turn_on(sound, start)
    assert sound.status(SERIAL).state is SoundState.PLAYING


async def test_a_failure_with_an_open_window_ends_audio_only(sound):
    start = Starter()
    await play(sound, start)
    await open_window(sound, start)
    start.players[0].end(1)
    sound.player_ended(SERIAL)
    assert sound.status(SERIAL) == ended(EndReason.STOPPED)
    await settle()
    assert start.running == [False]
    # The next window tries again, and doesn't turn Audio on.
    await open_window(sound, start)
    assert start.running == [False, True]
    assert sound.status(SERIAL) == ended(EndReason.STOPPED, window_plays=True)


# Following


async def test_tells_followers_about_changes_only(sound):
    calls = []
    unfollow = sound.follow(SERIAL, lambda: calls.append("here"))
    sound.follow(OTHER_SERIAL, lambda: calls.append("other"))
    start = Starter()
    await play(sound, start)
    turn_on(sound, start)
    assert calls == ["here", "here"]
    unfollow()
    sound.turn_off(SERIAL)
    assert calls == ["here", "here"]


async def test_closing_turns_audio_off(sound):
    start = Starter()
    await play(sound, start)
    await sound.close()
    assert start.running == [False]
    assert sound.status(SERIAL) == OFF
