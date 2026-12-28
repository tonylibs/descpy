import logging
import re
from collections.abc import Callable, Iterable, Sequence
from itertools import takewhile
from pathlib import Path

from descpy_api.domain.apps.entities import (
    MAX_PACKAGE_LENGTH,
    PACKAGE_PATTERN,
    AppKind,
    DeviceApp,
)
from descpy_api.domain.audio.entities import EndReason
from descpy_api.domain.errors import ToolError, ToolExecutionError
from descpy_api.domain.scrcpy.entities import Display, ScrcpyVersion
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.adb.recordings import records_phone_sound
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.sleeping_apps import list_sleeping_apps
from descpy_api.infrastructure.core.process_runner import (
    OwnedProcess,
    ProcessRunner,
    is_batch_file,
)
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args
from descpy_api.infrastructure.scrcpy.phone_sound import (
    PhoneSound,
    silent_window,
    sound_only,
    wants_phone_sound,
)
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

logger = logging.getLogger(__name__)

VERSION_TIMEOUT_SECONDS = 5.0
# It takes up to 3 seconds. The app gives up after 10.
DISPLAYS_TIMEOUT_SECONDS = 8.0
# It took up to 8 seconds on a device with only 22 apps. The app gives up after 35.
APPS_TIMEOUT_SECONDS = 30.0
# A camera that can't be opened ended scrcpy after up to 7 seconds. The app waits for 30.
WATCH_SECONDS = 10.0
# SDL's device detection can deadlock with scrcpy's exit on Windows, so that scrcpy never
# exits after a failed connection (see ADR-0003). Other platforms ignore the variable.
SCRCPY_ENV = {"SDL_WINDOWS_DETECT_DEVICE_HOTPLUG": "0"}
# Where scrcpy 5.0 copies its server to (SC_DEVICE_SERVER_PATH in its server.c). The loop ends
# by itself after about 5 seconds, because a server that crashed leaves the file there.
WAIT_FOR_SERVER = (
    "i=0; while [ -e /data/local/tmp/scrcpy-server.jar ]; "
    "do sleep 0.1; i=$((i+1)); if [ $i -ge 50 ]; then break; fi; done"
)
WAIT_FOR_SERVER_TIMEOUT_SECONDS = 8.0
_DISPLAY_LINE = re.compile(
    r"^\s*--display-id=(\d+)\s+\((?:(\d+x\d+)|size unknown)\)\s*$", re.MULTILINE | re.ASCII
)
_APPS_HEADER = "List of apps:"
_APP_KIND_BY_MARK = {" * ": AppKind.SYSTEM, " - ": AppKind.USER}
_LOG_PREFIXES = ("[server] ", "INFO: ", "WARN: ", "ERROR: ")

# What cmd.exe reads as more than text, inside or outside quotes.
_CMD_SPECIAL = re.compile(r'["%!^&|<>()\r\n]')


class _SoundPlayer:
    """The scrcpy without a window that plays the sound of a phone."""

    def __init__(self, process: OwnedProcess, adb_server: AdbServer, serial: str | None) -> None:
        self._process = process
        self._adb_server = adb_server
        self._serial = serial

    def is_running(self) -> bool:
        return self._process.is_running()

    def exit_code(self) -> int | None:
        return self._process.exit_code()

    def stop(self) -> None:
        self._process.stop()

    async def is_heard(self) -> bool:
        return await records_phone_sound(self._adb_server, self._serial)


class ScrcpyAdapter:
    """Uses the scrcpy and the adb that the runner finds.

    All adapters of the sidecar have to share one `starts` and one `sound`.
    """

    def __init__(
        self, runner: ProcessRunner, adb_server: AdbServer, starts: StartQueue, sound: PhoneSound
    ) -> None:
        self._runner = runner
        self._adb_server = adb_server
        self._starts = starts
        self._sound = sound

    async def get_version(self) -> ScrcpyVersion:
        return await get_scrcpy_version(self._runner, self._runner.resolve("scrcpy"))

    async def list_displays(self, serial: str) -> list[Display]:
        output = await self._list("displays", serial, timeout=DISPLAYS_TIMEOUT_SECONDS)
        return parse_displays(output)

    async def list_apps(self, serial: str) -> list[DeviceApp]:
        output = await self._list("apps", serial, timeout=APPS_TIMEOUT_SECONDS)
        apps = parse_apps(output)
        packages = {app.package for app in apps}
        sleeping = await self._list_sleeping_apps(serial)
        return [*apps, *(app for app in sleeping if app.package not in packages)]

    async def launch(self, options: ScrcpyOptions) -> None:
        scrcpy, adb = self._resolve_tools()
        await self._wait_for_turn(options.serial)
        if not wants_phone_sound(options):
            await launch_scrcpy(self._runner, scrcpy, build_launch_args(scrcpy, options), adb=adb)
            return
        serial = options.serial
        self._sound.window_opens(serial)
        try:
            await launch_scrcpy(
                self._runner,
                scrcpy,
                build_launch_args(scrcpy, silent_window(options)),
                adb=adb,
                on_exit=lambda _exit_code: self._sound.window_closed(serial),
            )
        except ToolError:
            self._sound.window_closed(serial)
            raise
        # The app gives up on Mirror and Dex after 10 seconds, so nobody waits for the sound.
        self._sound.play_soon(serial, lambda: self._start_sound(scrcpy, adb, options))

    async def turn_sound_on(self, serial: str, if_it_fails: EndReason) -> None:
        """Play the sound of a phone until it is turned off, also without a window."""
        scrcpy, adb = self._resolve_tools()
        options = ScrcpyOptions(serial=serial)
        self._sound.turn_on(serial, lambda: self._start_sound(scrcpy, adb, options), if_it_fails)

    async def _start_sound(
        self, scrcpy: Path, adb: Path, options: ScrcpyOptions
    ) -> _SoundPlayer | None:
        serial = options.serial
        await self._wait_for_turn(serial)
        # A window that failed has usually ended by now.
        if not self._sound.is_wanted(serial):
            return None
        process = await self._runner.launch_owned(
            scrcpy,
            build_scrcpy_args(sound_only(options)),
            tool="scrcpy",
            env=_environment(adb),
            on_exit=lambda _exit_code: self._sound.player_ended(serial),
        )
        return _SoundPlayer(process, self._adb_server, serial)

    async def _list(self, what: str, serial: str, *, timeout: float) -> str:
        scrcpy, adb = self._resolve_tools()
        await self._wait_for_turn(serial)
        return await self._runner.run(
            scrcpy,
            [f"--list-{what}", f"--serial={serial}"],
            tool="scrcpy",
            command=what,
            timeout=timeout,
            env=_environment(adb),
        )

    async def launch_watched(self, options: ScrcpyOptions) -> None:
        """Start scrcpy as it is. Only Camera uses this, and it plays no sound of the phone."""
        scrcpy, adb = self._resolve_tools()
        await self._wait_for_turn(options.serial)
        exit_code = await self._runner.launch_watched(
            scrcpy,
            build_launch_args(scrcpy, options),
            tool="scrcpy",
            env=_environment(adb),
            seconds=WATCH_SECONDS,
        )
        # Codes 1 and 2 can't be told apart: the same failure ends with either.
        if exit_code:
            raise ToolExecutionError(f"scrcpy ended early with exit status {exit_code}")

    async def _list_sleeping_apps(self, serial: str) -> list[DeviceApp]:
        try:
            return await list_sleeping_apps(self._adb_server, serial)
        except ToolError as exc:
            # The others are worth showing without them.
            logger.warning("could not list the sleeping apps: %s", exc)
            return []

    async def _wait_for_turn(self, serial: str | None) -> None:
        async def wait_for_server() -> None:
            try:
                await self._adb_server.shell(
                    serial,
                    WAIT_FOR_SERVER,
                    command="shell",
                    timeout=WAIT_FOR_SERVER_TIMEOUT_SECONDS,
                )
            except ToolError as exc:
                # scrcpy then fails for the same reason, or starts all the same.
                logger.warning("could not wait for the last start of scrcpy: %s", exc)

        await self._starts.wait_for_turn(serial, wait_for_server)

    def _resolve_tools(self) -> tuple[Path, Path]:
        """Find both tools first, so that a missing one is reported without waiting."""
        return self._runner.resolve("scrcpy"), self._runner.resolve("adb")


async def get_scrcpy_version(
    runner: ProcessRunner, path: Path, timeout: float = VERSION_TIMEOUT_SECONDS
) -> ScrcpyVersion:
    binary = path.resolve()
    output = await runner.run(
        binary, ["--version"], tool="scrcpy", command="version", timeout=timeout
    )
    return ScrcpyVersion(version=parse_version(output), path=binary)


async def launch_scrcpy(
    runner: ProcessRunner,
    path: Path,
    args: Sequence[str],
    *,
    adb: Path,
    on_exit: Callable[[int], None] | None = None,
) -> None:
    """Start scrcpy and return without waiting for it to exit.

    `on_exit` gets its exit code in another thread.
    """
    await runner.launch(path, args, tool="scrcpy", env=_environment(adb), on_exit=on_exit)


def build_launch_args(scrcpy: Path, options: ScrcpyOptions) -> list[str]:
    """Return the arguments for this scrcpy, with a title that is safe for a batch file.

    Windows runs a batch file with cmd.exe, which reads the arguments as commands again. An
    app's name comes from the phone, so it could run a program on the computer.
    """
    if options.window_title is not None and is_batch_file(scrcpy):
        title = _CMD_SPECIAL.sub(" ", options.window_title)
        options = options.model_copy(update={"window_title": title})
    return build_scrcpy_args(options)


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


def parse_apps(output: str) -> list[DeviceApp]:
    """Return the apps that `--list-apps` printed, in its order.

    An app is a mark, its name and its package. scrcpy puts the package of an app with a
    long name on the next line, and a name can hold a line break itself, so an app reaches
    to the next mark and its last word is the package.
    """
    lines = iter(output.splitlines())
    if not any(line.rstrip().endswith(_APPS_HEADER) for line in lines):
        raise ToolExecutionError("scrcpy apps output could not be parsed")
    apps: dict[str, DeviceApp] = {}
    skipped = 0
    for kind, text in _app_entries(lines):
        *name, package = text.split() or [""]
        if len(package) > MAX_PACKAGE_LENGTH or not re.fullmatch(PACKAGE_PATTERN, package):
            skipped += 1
            continue
        apps.setdefault(package, DeviceApp(" ".join(name) or package, package, kind))
    if skipped:
        logger.warning("skipped %d apps without a valid package", skipped)
    return list(apps.values())


def _app_entries(lines: Iterable[str]) -> list[tuple[AppKind, str]]:
    """Return the kind and the text of each app, up to the first log line."""
    entries: list[tuple[AppKind, str]] = []
    for line in takewhile(lambda line: not line.startswith(_LOG_PREFIXES), lines):
        kind = _APP_KIND_BY_MARK.get(line[:3])
        if kind is not None:
            entries.append((kind, line[3:]))
        elif entries:
            last_kind, text = entries[-1]
            entries[-1] = (last_kind, f"{text} {line}")
    return entries


def parse_version(output: str) -> str:
    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    match = re.match(r"^scrcpy\s+(\S+)", first_line)
    if match is None:
        raise ToolExecutionError("scrcpy version output could not be parsed")
    return match.group(1)
