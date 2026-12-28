from descpy_api.application.devices.require_android import require_android
from descpy_api.domain.audio.entities import MIN_AUDIO_API_LEVEL, MIN_AUDIO_RELEASE, EndReason
from descpy_api.domain.audio.ports import SoundStarter
from descpy_api.domain.devices.ports import AndroidVersionReader


class StartAudio:
    """Play the sound of a phone without a window."""

    def __init__(self, android_versions: AndroidVersionReader, sound: SoundStarter) -> None:
        self._android_versions = android_versions
        self._sound = sound

    async def execute(self, serial: str) -> None:
        android = await require_android(
            self._android_versions,
            serial,
            api_level=MIN_AUDIO_API_LEVEL,
            release=MIN_AUDIO_RELEASE,
            feature="Audio",
        )
        needs_unlocking = android.api_level == MIN_AUDIO_API_LEVEL
        await self._sound.turn_sound_on(
            serial, EndReason.UNLOCK_PHONE if needs_unlocking else EndReason.COULD_NOT_START
        )
