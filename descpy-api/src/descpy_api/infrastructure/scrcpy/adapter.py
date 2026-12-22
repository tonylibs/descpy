import re
from collections.abc import Sequence
from pathlib import Path

from descpy_api.domain.errors import ToolExecutionError
from descpy_api.domain.scrcpy.entities import Display, ScrcpyVersion
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

VERSION_TIMEOUT_SECONDS = 5.0
# It takes up to 3 seconds. The app gives up after 10.
DISPLAYS_TIMEOUT_SECONDS = 8.0
# A camera that can't be opened ended scrcpy after up to 7 seconds. The app waits for 20.
WATCH_SECONDS = 10.0
# SDL's device detection can deadlock with scrcpy's exit on Windows, so that scrcpy never
# exits after a failed connection (see ADR-0003). Other platforms ignore the variable.
SCRCPY_ENV = {"SDL_WINDOWS_DETECT_DEVICE_HOTPLUG": "0"}
_DISPLAY_LINE = re.compile(
    r"^\s*--display-id=(\d+)\s+\((?:(\d+x\d+)|size unknown)\)\s*$", re.MULTILINE | re.ASCII
)


class ScrcpyAdapter:
    """Uses the scrcpy and the adb that the runner finds."""

    def __init__(self, runner: ProcessRunner) -> None:
        self._runner = runner

    async def get_version(self) -> ScrcpyVersion:
        return await get_scrcpy_version(self._runner, self._runner.resolve("scrcpy"))

    async def list_displays(self, serial: str) -> list[Display]:
        output = await self._runner.run(
            self._runner.resolve("scrcpy"),
            ["--list-displays", f"--serial={serial}"],
            tool="scrcpy",
            command="displays",
            timeout=DISPLAYS_TIMEOUT_SECONDS,
            env=_environment(self._runner.resolve("adb")),
        )
        return parse_displays(output)

    async def launch(self, options: ScrcpyOptions) -> None:
        await launch_scrcpy(
            self._runner,
            self._runner.resolve("scrcpy"),
            build_scrcpy_args(options),
            adb=self._runner.resolve("adb"),
        )

    async def launch_watched(self, options: ScrcpyOptions) -> None:
        exit_code = await self._runner.launch_watched(
            self._runner.resolve("scrcpy"),
            build_scrcpy_args(options),
            tool="scrcpy",
            env=_environment(self._runner.resolve("adb")),
            seconds=WATCH_SECONDS,
        )
        # Codes 1 and 2 can't be told apart: the same failure ends with either.
        if exit_code:
            raise ToolExecutionError(f"scrcpy ended early with exit status {exit_code}")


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
    """Start scrcpy and return without waiting for it to exit."""
    await runner.launch(path, args, tool="scrcpy", env=_environment(adb))


def _environment(adb: Path) -> dict[str, str]:
    """Return what to add to the environment of a scrcpy that connects to a device.

    It uses the given adb. Two adb versions would keep stopping each other's server, so
    listing devices with another one could end a running mirror.
    """
    return {**SCRCPY_ENV, "ADB": str(adb.resolve())}


def parse_displays(output: str) -> list[Display]:
    """Return the displays that `--list-displays` printed between its log lines."""
    displays = [Display(int(id), size or None) for id, size in _DISPLAY_LINE.findall(output)]
    if not displays:
        raise ToolExecutionError("scrcpy displays output could not be parsed")
    return displays


def parse_version(output: str) -> str:
    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    match = re.match(r"^scrcpy\s+(\S+)", first_line)
    if match is None:
        raise ToolExecutionError("scrcpy version output could not be parsed")
    return match.group(1)
