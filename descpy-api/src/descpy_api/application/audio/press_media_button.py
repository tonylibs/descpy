import logging

from descpy_api.domain.audio.entities import MediaButton, SoundState
from descpy_api.domain.audio.ports import MediaControl, SoundSwitch
from descpy_api.domain.errors import AudioOffError, ToolExecutionError

logger = logging.getLogger(__name__)

# The app shows this to the user as it is.
_NOT_SENT = (
    "The button press may not have reached the phone. Check that it is connected, then try again."
)


class PressMediaButton:
    """Press a button for the app that plays on a phone, at most once."""

    def __init__(self, sound: SoundSwitch, media: MediaControl) -> None:
        self._sound = sound
        self._media = media

    async def execute(self, serial: str, button: MediaButton) -> None:
        if self._sound.status(serial).state is not SoundState.PLAYING:
            raise AudioOffError("The sound of this phone isn't on.")
        try:
            await self._media.press(serial, button)
        except ToolExecutionError as exc:
            logger.warning("could not press a media button: %s", exc)
            raise ToolExecutionError(_NOT_SENT) from exc
