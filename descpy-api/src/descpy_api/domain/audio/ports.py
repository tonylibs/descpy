from collections.abc import Callable
from typing import Protocol

from descpy_api.domain.audio.entities import (
    AudioUpdate,
    EndReason,
    MediaButton,
    NowPlaying,
    SoundStatus,
)


class SoundStarter(Protocol):
    async def turn_sound_on(self, serial: str, if_it_fails: EndReason) -> None:
        """Turn Audio on, without waiting for the sound.

        `if_it_fails` is the reason to give if the sound never plays. Raises
        `ToolUnavailableError` if a tool is missing.
        """
        ...


class SoundSwitch(Protocol):
    """The state of Audio for each phone."""

    def turn_off(self, serial: str) -> None:
        """Turn Audio off at once. The sound goes on if a window plays it."""
        ...

    def status(self, serial: str) -> SoundStatus: ...

    def follow(self, serial: str, on_change: Callable[[], None]) -> Callable[[], None]:
        """Call `on_change` in any thread after each change, until the result is called."""
        ...


class MediaControl(Protocol):
    """The app on a phone that gets the buttons of a headset."""

    async def read_now_playing(self, serial: str) -> NowPlaying | None:
        """Return None if there is no such app; raises `ToolError` when it can't be read."""
        ...

    async def press(self, serial: str, button: MediaButton) -> None:
        """Press a button at most once; raises `ToolError` if it may not have arrived."""
        ...


class AudioChanges(Protocol):
    """The state of Audio and what plays on one phone, followed until closed."""

    async def next(self) -> AudioUpdate | None:
        """Wait for an update that differs from the last one; None once closed."""
        ...

    def close(self) -> None:
        """Stop following, which ends a waiting `next` too."""
        ...
