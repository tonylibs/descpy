"""Play the sound of each phone once, while its windows are silent (see ADR-0013).

scrcpy captures the sound of the whole phone, so every window with sound would play all of
it, and several windows give an echo.
"""

import asyncio
import logging
import threading
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from descpy_api.domain.errors import ToolError
from descpy_api.domain.scrcpy.options import ScrcpyOptions

logger = logging.getLogger(__name__)

_PHONE_SOURCES = ("output", "playback")
# Starting a process takes a fraction of it. Waiting for a turn can take longer, but starts
# nothing any more once the sound is stopped.
CLOSE_SECONDS = 1.0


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
        }
    )


def _set_options(options: ScrcpyOptions) -> list[tuple[str, object]]:
    return list(options.model_dump(exclude_defaults=True).items())


def _is_audio(name: str) -> bool:
    return "audio" in name.split("_")


class Player(Protocol):
    """The process that plays the sound of a phone. Both methods return at once."""

    def is_running(self) -> bool: ...

    def stop(self) -> None: ...


type StartPlayer = Callable[[], Awaitable[Player | None]]


@dataclass
class _Phone:
    windows: int = 0
    player: Player | None = None
    is_starting: bool = False


class PhoneSound:
    """Counts the open windows that want sound, and keeps one player per phone for them.

    The end of a window is reported from another thread, so a lock guards the state.
    """

    def __init__(self) -> None:
        self._phones: defaultdict[str | None, _Phone] = defaultdict(_Phone)
        self._lock = threading.Lock()
        self._tasks: set[asyncio.Task[None]] = set()

    def window_opens(self, serial: str | None) -> None:
        """Count a window. Call it before the window starts, so that it can't end first."""
        with self._lock:
            self._phones[serial].windows += 1

    def window_closed(self, serial: str | None) -> None:
        """Stop the sound if this was the last window."""
        with self._lock:
            phone = self._phones[serial]
            phone.windows = max(0, phone.windows - 1)
            if not phone.windows:
                _stop(phone)

    def is_wanted(self, serial: str | None) -> bool:
        with self._lock:
            return self._phones[serial].windows > 0

    def play_soon(self, serial: str | None, start: StartPlayer) -> None:
        """Call `play` without waiting for it."""
        task = asyncio.create_task(self.play(serial, start))
        # The event loop keeps only a weak reference.
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def play(self, serial: str | None, start: StartPlayer) -> None:
        """Start a player if a window wants sound and none plays it yet.

        `start` may return None if the sound is no longer wanted. A failure is only logged:
        the window is open already, and the next one tries again.
        """
        with self._lock:
            phone = self._phones[serial]
            is_playing = phone.player is not None and phone.player.is_running()
            if not phone.windows or is_playing or phone.is_starting:
                return
            phone.is_starting = True
        player = None
        try:
            player = await start()
        except ToolError as exc:
            logger.warning("could not play the sound of the phone: %s", exc)
        finally:
            with self._lock:
                phone.is_starting = False
                phone.player = player
                if not phone.windows:
                    _stop(phone)

    def stop_all(self) -> None:
        """Stop the sound of every phone. The windows stay open."""
        with self._lock:
            for phone in self._phones.values():
                phone.windows = 0
                _stop(phone)

    async def close(self) -> None:
        """Stop the sound of every phone, also one that is just starting."""
        self.stop_all()
        # Cancelling a start would lose the process that a thread is starting for it.
        if self._tasks:
            await asyncio.wait(self._tasks, timeout=CLOSE_SECONDS)


def _stop(phone: _Phone) -> None:
    if phone.player is not None:
        phone.player.stop()
        phone.player = None
