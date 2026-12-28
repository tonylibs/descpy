"""The app on a phone that gets the buttons of a headset.

Its track is private: no error and no log may hold any of the phone's output.
"""

import re

from descpy_api.domain.audio.entities import MediaButton, NowPlaying
from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.adb.server import AdbServer

SESSIONS_COMMAND = "dumpsys media_session"
SESSIONS_TIMEOUT_SECONDS = 2.0
BUTTON_TIMEOUT_SECONDS = 5.0
# Unlike `input keyevent`, this doesn't ask the app in the foreground first, which could keep
# the key for itself.
BUTTON_COMMANDS = {
    MediaButton.PREVIOUS: "cmd media_session dispatch previous",
    MediaButton.PLAY_PAUSE: "cmd media_session dispatch play-pause",
    MediaButton.NEXT: "cmd media_session dispatch next",
}
# More than the screen shows. The app chooses the text, so it can be of any length.
MAX_TRACK_LENGTH = 300

# A phone call gets the buttons through this session, before any other.
_CALL = re.compile(r"^Global priority session is .*?^\s*active=(true|false)", re.DOTALL | re.M)
_BUTTON_SESSION = re.compile(r"^\s*Media button session is (.+?)\s*$", re.MULTILINE)
_NO_SESSION = "null"
_PACKAGE = re.compile(r"^\s*package=(\S+)\s*$", re.MULTILINE)
# Newer versions of Android write `state=PLAYING(3)`, older ones `state=3`.
_STATE = re.compile(r"^\s*state=PlaybackState \{state=(?:\w+\()?(\d+).*?, actions=(\d+)", re.M)
# The text can hold line breaks, so it reaches to the line that always follows it.
_DESCRIPTION = re.compile(r"^\s*metadata: size=\d+, description=(.*)", re.DOTALL | re.MULTILINE)
_END_OF_SESSION = re.compile(r"^\s*queueTitle=", re.MULTILINE)

# Constants of android.media.session.PlaybackState.
_PAUSED_STATES = {1, 2}  # stopped, paused
_PLAYING_STATES = {3, 4, 5, 6, 8, 9, 10, 11}  # also seeking, buffering and skipping
_ACTIONS = {
    MediaButton.PREVIOUS: 1 << 4,
    MediaButton.PLAY_PAUSE: 1 << 1 | 1 << 2 | 1 << 9,  # pause, play, play or pause
    MediaButton.NEXT: 1 << 5,
}


class AdbMediaControl:
    """Asks and controls the app through the phone's own `media_session` service."""

    def __init__(self, server: AdbServer) -> None:
        self._server = server

    async def read_now_playing(self, serial: str) -> NowPlaying | None:
        output = await self._server.shell(
            serial, SESSIONS_COMMAND, command="media session", timeout=SESSIONS_TIMEOUT_SECONDS
        )
        return parse_now_playing(output)

    async def press(self, serial: str, button: MediaButton) -> None:
        await self._server.shell(
            serial,
            BUTTON_COMMANDS[button],
            command="media button",
            timeout=BUTTON_TIMEOUT_SECONDS,
            # The phone may have got it, and a second one would skip another track.
            repeat=False,
        )


def parse_now_playing(output: str) -> NowPlaying | None:
    """Return what the app says that gets the buttons, or None if there is no such app."""
    output = output.replace("\r\n", "\n")
    session = _BUTTON_SESSION.search(output)
    if session is None:
        raise _could_not_parse()
    if session[1] == _NO_SESSION or _is_in_call(output[: session.start()]):
        return None
    details = _details_of(session[1], output[session.end() :])
    package = _PACKAGE.search(details)
    if package is None:
        raise _could_not_parse()
    is_playing, buttons = _parse_state(details)
    return NowPlaying(package[1], _parse_track(details), is_playing, buttons)


def _is_in_call(output: str) -> bool:
    call = _CALL.search(output)
    return call is not None and call[1] == "true"


def _details_of(session: str, output: str) -> str:
    """Return the lines about this session, whose first line ends with its name."""
    start = re.search(rf"^.*(?:^|\s){re.escape(session)}\s*$", output, re.MULTILINE)
    end = _END_OF_SESSION.search(output, start.end()) if start else None
    if start is None or end is None:
        raise _could_not_parse()
    return output[start.end() : end.start()]


def _parse_state(details: str) -> tuple[bool | None, frozenset[MediaButton]]:
    state = _STATE.search(details)
    if state is None:
        return None, frozenset(MediaButton)
    code, actions = int(state[1]), int(state[2])
    is_playing = True if code in _PLAYING_STATES else False if code in _PAUSED_STATES else None
    # An app that names no action at all didn't fill them in.
    supported = {button for button, bits in _ACTIONS.items() if actions & bits or not actions}
    return is_playing, frozenset(supported)


def _parse_track(details: str) -> str | None:
    """Return title, subtitle and description, which Android joins with commas."""
    description = _DESCRIPTION.search(details)
    if description is None:
        return None
    printable = "".join(char if char.isprintable() else " " for char in description[1])
    parts = (part.strip() for part in " ".join(printable.split()).split(", "))
    track = ", ".join(part for part in parts if part not in ("", "null"))
    return track[:MAX_TRACK_LENGTH] or None


def _could_not_parse() -> ToolExecutionError:
    return ToolExecutionError("adb media session output could not be parsed")
