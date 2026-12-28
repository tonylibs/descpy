"""Play the sound of each phone once, while its windows are silent (see ADR-0013).

scrcpy captures the sound of the whole phone, so every window with sound would play all of
it, and several windows give an echo. The user can also turn the sound on without a window,
which is called Audio here (see ADR-0018).
"""

import asyncio
import logging
import threading
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol

from descpy_api.domain.audio.entities import EndReason, SoundState, SoundStatus
from descpy_api.domain.errors import ToolError
from descpy_api.domain.scrcpy.options import ScrcpyOptions

logger = logging.getLogger(__name__)

_PHONE_SOURCES = ("output", "playback")
# Starting a process takes a fraction of it. Waiting for a turn can take longer, but starts
# nothing any more once the sound is stopped.
CLOSE_SECONDS = 1.0
# How often to ask a phone whether its sound is captured, which takes it about 3 seconds.
LISTEN_SECONDS = 0.5
# A phone that doesn't tell is believed to play by then. scrcpy ends earlier if it refuses.
SILENT_START_SECONDS = 10.0
# scrcpy's exit code after it lost the connection (SCRCPY_EXIT_DISCONNECTED).
_DISCONNECTED = 2


def wants_phone_sound(options: ScrcpyOptions) -> bool:
    """Whether a scrcpy with these options plays what the phone plays, not its microphone."""
    if options.no_audio or options.no_audio_playback:
        return False
    default = "mic" if options.video_source == "camera" else "output"
    return (options.audio_source or default) in _PHONE_SOURCES


def silent_window(options: ScrcpyOptions) -> ScrcpyOptions:
    """Return the options for the window without its sound."""
    others = {name: value for name, value in _set_options(options) if not _is_audio(name)}
    return ScrcpyOptions.model_validate({**others, "no_audio": True})


def sound_only(options: ScrcpyOptions) -> ScrcpyOptions:
    """Return the options for playing the sound of the window without a window."""
    audio = {name: value for name, value in _set_options(options) if _is_audio(name)}
    return ScrcpyOptions.model_validate(
        {
            **audio,
            "serial": options.serial,
            "no_video": True,
            "no_window": True,
            "no_control": True,
            # Without it, scrcpy runs on in silence if the phone refuses its sound.
            "require_audio": True,
        }
    )


def _set_options(options: ScrcpyOptions) -> list[tuple[str, object]]:
    return list(options.model_dump(exclude_defaults=True).items())


def _is_audio(name: str) -> bool:
    return "audio" in name.split("_")


class Player(Protocol):
    """The process that plays the sound of a phone."""

    def is_running(self) -> bool: ...

    def exit_code(self) -> int | None: ...

    def stop(self) -> None:
        """End the process, and return at once."""
        ...

    async def is_heard(self) -> bool:
        """Whether the phone says that its sound is captured. False if it can't be read."""
        ...


type StartPlayer = Callable[[], Awaitable[Player | None]]


@dataclass
class _Phone:
    windows: int = 0
    player: Player | None = None
    is_starting: bool = False
    # The player is known to play, and doesn't only try to.
    is_heard: bool = False
    audio: SoundState = SoundState.OFF
    reason: EndReason | None = None
    if_it_fails: EndReason = EndReason.COULD_NOT_START

    @property
    def status(self) -> SoundStatus:
        has_player = self.is_starting or self.player is not None
        return SoundStatus(self.audio, self.reason, window_plays=self.windows > 0 and has_player)

    @property
    def is_wanted(self) -> bool:
        return self.windows > 0 or self.status.is_on

    def stop_if_unwanted(self) -> None:
        if self.player is not None and not self.is_wanted:
            self.player.stop()
            self.forget_player()

    def forget_player(self) -> None:
        self.player = None
        self.is_heard = False

    def end_audio(self, reason: EndReason) -> None:
        """Say why the sound ended, if the user had turned it on."""
        if self.status.is_on:
            self.audio, self.reason = SoundState.ENDED, reason


class PhoneSound:
    """Keeps one player per phone, while a window wants its sound or Audio is on.

    The end of a window or a player is reported from another thread, so a lock guards the state.
    """

    def __init__(self) -> None:
        self._phones: defaultdict[str | None, _Phone] = defaultdict(_Phone)
        self._followers: defaultdict[str | None, list[Callable[[], None]]] = defaultdict(list)
        self._lock = threading.Lock()
        self._tasks: set[asyncio.Task[None]] = set()

    def window_opens(self, serial: str | None) -> None:
        """Count a window. Call it before the window starts, so that it can't end first."""
        with self._changing(serial) as phone:
            phone.windows += 1

    def window_closed(self, serial: str | None) -> None:
        """Stop the sound if this was the last window and Audio is off."""
        with self._changing(serial) as phone:
            phone.windows = max(0, phone.windows - 1)
            phone.stop_if_unwanted()

    def turn_on(self, serial: str, start: StartPlayer, if_it_fails: EndReason) -> None:
        """Turn Audio on, and call `play` without waiting for it."""
        with self._changing(serial) as phone:
            if phone.status.is_on:
                return
            _notice_end(phone)
            phone.audio = SoundState.PLAYING if phone.is_heard else SoundState.CONNECTING
            phone.reason = None
            phone.if_it_fails = if_it_fails
        self.play_soon(serial, start)

    def turn_off(self, serial: str) -> None:
        """Turn Audio off at once. The sound goes on if a window wants it."""
        with self._changing(serial) as phone:
            phone.audio, phone.reason = SoundState.OFF, None
            phone.stop_if_unwanted()

    def status(self, serial: str) -> SoundStatus:
        with self._lock:
            return self._phones[serial].status

    def follow(self, serial: str, on_change: Callable[[], None]) -> Callable[[], None]:
        """Call `on_change` in any thread after each change, until the result is called.

        It must return at once, and must not call this object.
        """
        with self._lock:
            self._followers[serial].append(on_change)

        def unfollow() -> None:
            with self._lock:
                self._followers[serial].remove(on_change)

        return unfollow

    def player_ended(self, serial: str | None) -> None:
        """Look whether the player still runs. No other one starts by itself."""
        with self._changing(serial) as phone:
            _notice_end(phone)

    def is_wanted(self, serial: str | None) -> bool:
        with self._lock:
            return self._phones[serial].is_wanted

    def play_soon(self, serial: str | None, start: StartPlayer) -> None:
        """Call `play` without waiting for it."""
        task = asyncio.create_task(self.play(serial, start))
        # The event loop keeps only a weak reference.
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def play(self, serial: str | None, start: StartPlayer) -> None:
        """Start a player if the sound is wanted and none plays it yet.

        `start` may return None if the sound is no longer wanted. A failure is logged and, if
        Audio is on, reported by `status`. The next window tries again.
        """
        while self._claim_start(serial):
            if await self._start(serial, start):
                break
        await self._wait_until_heard(serial)

    def _claim_start(self, serial: str | None) -> bool:
        with self._changing(serial) as phone:
            _notice_end(phone)
            if not phone.is_wanted or phone.player is not None or phone.is_starting:
                return False
            phone.is_starting = True
            return True

    async def _start(self, serial: str | None, start: StartPlayer) -> bool:
        """Return False if it was given up as unwanted, which may have changed again."""
        player = None
        has_failed = True
        try:
            player = await start()
            has_failed = False
        except ToolError as exc:
            logger.warning("could not play the sound of the phone: %s", exc)
        finally:
            with self._changing(serial) as phone:
                phone.is_starting = False
                phone.player = player
                if has_failed:
                    phone.end_audio(phone.if_it_fails)
                phone.stop_if_unwanted()
                # It can have ended before it was known here.
                _notice_end(phone)
        return has_failed or player is not None

    async def _wait_until_heard(self, serial: str | None) -> None:
        """Turn "connecting" into "playing" once there is evidence for it."""
        waited_for = self._connecting_player(serial)
        if waited_for is None:
            return
        deadline = time.monotonic() + SILENT_START_SECONDS
        while self._connecting_player(serial) is waited_for:
            if await waited_for.is_heard() or time.monotonic() >= deadline:
                with self._changing(serial) as phone:
                    if phone.player is waited_for and waited_for.is_running():
                        phone.is_heard = True
                        if phone.audio is SoundState.CONNECTING:
                            phone.audio = SoundState.PLAYING
                return
            await asyncio.sleep(LISTEN_SECONDS)

    def _connecting_player(self, serial: str | None) -> Player | None:
        with self._lock:
            phone = self._phones[serial]
            return phone.player if phone.audio is SoundState.CONNECTING else None

    def stop_all(self) -> None:
        """Stop the sound of every phone. The windows stay open."""
        with self._lock:
            serials = list(self._phones)
        for serial in serials:
            with self._changing(serial) as phone:
                phone.windows = 0
                phone.audio, phone.reason = SoundState.OFF, None
                phone.stop_if_unwanted()

    async def close(self) -> None:
        """Stop the sound of every phone, also one that is just starting."""
        self.stop_all()
        # Cancelling a start would lose the process that a thread is starting for it.
        if self._tasks:
            await asyncio.wait(self._tasks, timeout=CLOSE_SECONDS)

    @contextmanager
    def _changing(self, serial: str | None) -> Iterator[_Phone]:
        """Hold the lock for a change, and tell those who follow the phone about it."""
        with self._lock:
            phone = self._phones[serial]
            before = phone.status
            yield phone
            if phone.status != before:
                for on_change in self._followers[serial]:
                    on_change()


def _notice_end(phone: _Phone) -> None:
    """Forget a player that ended by itself, and say why."""
    if phone.player is None or phone.player.is_running():
        return
    if phone.player.exit_code() == _DISCONNECTED:
        reason = EndReason.DISCONNECTED
    elif phone.audio is SoundState.CONNECTING:
        reason = phone.if_it_fails
    else:
        reason = EndReason.STOPPED
    logger.warning("the sound of the phone ended with exit status %s", phone.player.exit_code())
    phone.forget_player()
    phone.end_audio(reason)
