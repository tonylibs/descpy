"""Tell the scrcpy that plays the sound of a phone from the others that a test started."""


def without_sound(spawned) -> list[tuple]:
    """Leave out the players, which start in the background at any time after a window."""
    return [call for call in spawned if "--no-window" not in call[0][0]]
