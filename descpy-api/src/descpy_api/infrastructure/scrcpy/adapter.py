import re
from collections.abc import Sequence
from pathlib import Path

from descpy_api.domain.errors import ToolExecutionError
from descpy_api.domain.scrcpy.entities import ScrcpyVersion
from descpy_api.infrastructure.core.process_runner import ProcessRunner

VERSION_TIMEOUT_SECONDS = 5.0
# SDL's device detection can deadlock with scrcpy's exit on Windows, so that scrcpy never
# exits after a failed connection (see ADR-0003). Other platforms ignore the variable.
SCRCPY_ENV = {"SDL_WINDOWS_DETECT_DEVICE_HOTPLUG": "0"}


class ScrcpyAdapter:
    """Provides the version of the scrcpy that the runner finds."""

    def __init__(self, runner: ProcessRunner) -> None:
        self._runner = runner

    async def get_version(self) -> ScrcpyVersion:
        return await get_scrcpy_version(self._runner, self._runner.resolve("scrcpy"))


async def get_scrcpy_version(
    runner: ProcessRunner, path: Path, timeout: float = VERSION_TIMEOUT_SECONDS
) -> ScrcpyVersion:
    binary = path.resolve()
    output = await runner.run(
        binary, ["--version"], tool="scrcpy", command="version", timeout=timeout
    )
    return ScrcpyVersion(version=parse_version(output), path=binary)


async def launch_scrcpy(
    runner: ProcessRunner, path: Path, args: Sequence[str], *, adb: Path
) -> None:
    """Start scrcpy and return without waiting for it to exit.

    scrcpy uses the given adb. Two adb versions would keep stopping each other's server,
    so listing devices with another one could end a running mirror.
    """
    await runner.launch(path, args, tool="scrcpy", env={**SCRCPY_ENV, "ADB": str(adb.resolve())})


def parse_version(output: str) -> str:
    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    match = re.match(r"^scrcpy\s+(\S+)", first_line)
    if match is None:
        raise ToolExecutionError("scrcpy version output could not be parsed")
    return match.group(1)
