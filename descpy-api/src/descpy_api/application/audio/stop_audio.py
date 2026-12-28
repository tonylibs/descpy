from descpy_api.domain.audio.ports import SoundSwitch


class StopAudio:
    """Turn the sound of a phone off, also while it is connecting."""

    def __init__(self, sound: SoundSwitch) -> None:
        self._sound = sound

    def execute(self, serial: str) -> None:
        self._sound.turn_off(serial)
