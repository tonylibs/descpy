from pydantic import BaseModel, ConfigDict, Field

from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.domain.audio.entities import AudioUpdate, EndReason, MediaButton, SoundState


class AudioRequest(BaseModel):
    """The device whose sound to turn on or off."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial


class MediaButtonRequest(BaseModel):
    """A button to press for the app that plays on a device."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    button: MediaButton


class NowPlayingResponse(BaseModel):
    """What plays in the app that gets the media buttons."""

    track: str | None = Field(
        description="The app's text for the track, usually title, artist and album."
    )
    app: str | None = Field(description="The name of the app. Null while it isn't known.")
    is_playing: bool | None = Field(description="False if paused. Null if the app doesn't say.")
    buttons: list[MediaButton] = Field(description="The buttons that the app supports.")


class AudioResponse(BaseModel):
    """The sound of a device."""

    state: SoundState
    reason: EndReason | None = Field(description="Why the sound ended. Null in other states.")
    window_plays: bool = Field(
        description="An open window plays the sound, so it goes on after it is turned off here."
    )
    now_playing: NowPlayingResponse | None = Field(
        description="Null if the sound isn't playing, or if nothing is known."
    )

    @classmethod
    def of(cls, update: AudioUpdate) -> "AudioResponse":
        playing = update.now_playing
        return cls(
            state=update.status.state,
            reason=update.status.reason,
            window_plays=update.status.window_plays,
            now_playing=None
            if playing is None
            else NowPlayingResponse(
                track=playing.track,
                app=update.app,
                is_playing=playing.is_playing,
                buttons=[button for button in MediaButton if button in playing.buttons],
            ),
        )
