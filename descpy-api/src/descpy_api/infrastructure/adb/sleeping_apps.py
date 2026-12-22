"""Apps that the phone has put to sleep.

Samsung phones disable apps that weren't used for a while until they are opened again. Their
launcher still shows them, but `scrcpy --list-apps` leaves out every disabled app.
"""

import re
from pathlib import Path

from descpy_api.domain.apps.entities import MAX_PACKAGE_LENGTH, AppKind, DeviceApp
from descpy_api.domain.errors import ToolExecutionError
from descpy_api.infrastructure.core.process_runner import ProcessRunner

# It took 0.3 seconds on a phone with 64 sleeping apps. With the 30 seconds for the others, it
# stays below the 35 that the app waits.
SLEEPING_TIMEOUT_SECONDS = 4.0
_SEPARATOR = "==="
# Launcher entries, disabled packages, and those of them that the user installed. Where
# Android can't open a disabled app, it leaves the app out of the launcher entries too.
LIST_SLEEPING = f"; echo {_SEPARATOR}; ".join(
    [
        "cmd package query-activities --brief --user 0"
        " -a android.intent.action.MAIN -c android.intent.category.LAUNCHER",
        "pm list packages -d --user 0",
        "pm list packages -d -3 --user 0",
    ]
)
_ENTRY = re.compile(r"^\s*([A-Za-z0-9_.]+)/\S+\s*$", re.MULTILINE)
_PACKAGE = re.compile(r"^package:([A-Za-z0-9_.]+)\s*$", re.MULTILINE)


async def list_sleeping_apps(runner: ProcessRunner, adb: Path, serial: str) -> list[DeviceApp]:
    output = await runner.run(
        adb,
        ["-s", serial, "shell", LIST_SLEEPING],
        tool="adb",
        command="sleeping apps",
        timeout=SLEEPING_TIMEOUT_SECONDS,
    )
    return parse_sleeping_apps(output)


def parse_sleeping_apps(output: str) -> list[DeviceApp]:
    """Return the apps that `LIST_SLEEPING` found, named by their package.

    adb can't tell the name of an app.
    """
    parts = output.split(_SEPARATOR)
    if len(parts) != 3:
        raise ToolExecutionError("adb sleeping apps output could not be parsed")
    entries = set(_ENTRY.findall(parts[0]))
    disabled, by_user = (set(_PACKAGE.findall(part)) for part in parts[1:])
    return [
        DeviceApp(
            name=package,
            package=package,
            kind=AppKind.USER if package in by_user else AppKind.SYSTEM,
            asleep=True,
        )
        for package in sorted(entries & disabled)
        if len(package) <= MAX_PACKAGE_LENGTH
    ]
