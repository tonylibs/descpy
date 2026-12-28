from dataclasses import dataclass, field
from enum import StrEnum

# Android lets scrcpy capture the sound of a phone since Android 11.
MIN_AUDIO_API_LEVEL = 30
MIN_AUDIO_RELEASE = "11"


class SoundState(StrEnum):
    OFF = "off"
    CONNECTING = "connecting"
    PLAYING = "playing"
    ENDED = "ended"


class EndReason(StrEnum):
    """Why the sound ended without being turned off."""

    COULD_NOT_START = "could_not_start"
    # Android 11 shares its sound only if the phone is unlocked when it starts.
    UNLOCK_PHONE = "unlock_phone"
    DISCONNECTED = "disconnected"
    STOPPED = "stopped"


@dataclass(frozen=True)
class SoundStatus:
    """The state of Audio for one phone."""

    state: SoundState = SoundState.OFF
    # Only for `ENDED`.
    reason: EndReason | None = None
    # A window plays the sound, so it goes on after Audio is turned off.
    window_plays: bool = False

    @property
    def is_on(self) -> bool:
        return self.state in (SoundState.CONNECTING, SoundState.PLAYING)


class MediaButton(StrEnum):
    PREVIOUS = "previous"
    PLAY_PAUSE = "play_pause"
    NEXT = "next"


@dataclass(frozen=True)
class NowPlaying:
    """What the app that gets the media buttons says about itself."""

    package: str
    # Private, so it must not get into a log with the object.
    track: str | None = field(default=None, repr=False)
    # None if the app doesn't say.
    is_playing: bool | None = None
    buttons: frozenset[MediaButton] = frozenset(MediaButton)


@dataclass(frozen=True)
class AudioUpdate:
    """Everything that a client shows for one phone."""

    status: SoundStatus
    now_playing: NowPlaying | None = None
    # The name of the app in `now_playing`, once it is known.
    app: str | None = None
