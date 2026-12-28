"""Whether scrcpy captures the sound of a phone, as the phone itself reports it."""

import logging
import re

from descpy_api.domain.errors import ToolError
from descpy_api.infrastructure.adb.server import AdbServer

logger = logging.getLogger(__name__)

RECORDINGS_COMMAND = "dumpsys audio"
RECORDINGS_TIMEOUT_SECONDS = 2.0

# Android 11 to 16 list the recorders of all programs by number, and log what each one records.
_ACTIVE_RECORDER = re.compile(r"^riid (\d+); active\? true", re.MULTILINE)
# scrcpy's server runs as the shell, whose user ID is 2000. REMOTE_SUBMIX is the output of the
# phone, and not its microphone.
_SHELL_RECORDS_OUTPUT = re.compile(r"\brec \w+ riid:(\d+) uid:2000\b.*\bsrc:REMOTE_SUBMIX\b")


async def records_phone_sound(server: AdbServer, serial: str | None) -> bool:
    """Return False also if the phone doesn't answer or writes it in another way."""
    try:
        output = await server.shell(
            serial, RECORDINGS_COMMAND, command="recordings", timeout=RECORDINGS_TIMEOUT_SECONDS
        )
    except ToolError as exc:
        logger.info("could not read whether the sound of the phone is captured: %s", exc)
        return False
    return has_sound_capture(output)


def has_sound_capture(output: str) -> bool:
    active = set(_ACTIVE_RECORDER.findall(output))
    return not active.isdisjoint(_SHELL_RECORDS_OUTPUT.findall(output))
