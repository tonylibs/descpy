import asyncio
import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from descpy_api.domain.devices.entities import AndroidVersion, Device, DeviceState
from descpy_api.domain.errors import ToolError, ToolExecutionError
from descpy_api.infrastructure.core.process_runner import ProcessRunner

logger = logging.getLogger(__name__)

VERSION_TIMEOUT_SECONDS = 5.0
# Includes starting adb's background server, which takes about two seconds.
LIST_TIMEOUT_SECONDS = 5.0
NAME_TIMEOUT_SECONDS = 2.0
ANDROID_VERSION_TIMEOUT_SECONDS = 2.0

_LIST_HEADER = "List of devices attached"

_STATE_BY_ADB_STATE = {
    "device": DeviceState.READY,
    "unauthorized": DeviceState.UNAUTHORIZED,
    "authorizing": DeviceState.UNAUTHORIZED,
    "offline": DeviceState.OFFLINE,
    "connecting": DeviceState.OFFLINE,
    "recovery": DeviceState.OFFLINE,
    "sideload": DeviceState.OFFLINE,
    "rescue": DeviceState.OFFLINE,
    "bootloader": DeviceState.OFFLINE,
    "host": DeviceState.OFFLINE,
    "detached": DeviceState.OFFLINE,
    "no permissions": DeviceState.OFFLINE,
}

# Serials can contain spaces, so the first known state word marks where one ends.
_DEVICE_LINE = re.compile(
    rf"^(?P<serial>\S.*?)\s+(?P<state>{'|'.join(_STATE_BY_ADB_STATE)})(?:\s+(?P<details>.*))?$"
)
_MODEL = re.compile(r"(?:^|\s)model:(\S+)")
# The device's shell runs both, so that asking once is enough.
_ANDROID_VERSION_COMMAND = "getprop ro.build.version.sdk ; getprop ro.build.version.release".split()
_ANDROID_VERSION = re.compile(r"([0-9]{1,4})\r?\n(\S[^\r\n]*)")


@dataclass(frozen=True)
class AttachedDevice:
    """A device as adb lists it, with the model as adb writes it."""

    serial: str
    state: DeviceState
    model: str | None


@dataclass(frozen=True)
class DeviceDetails:
    """What a ready device told about itself; None for what it didn't."""

    own_name: str | None = None
    android: AndroidVersion | None = None


async def get_adb_version(
    runner: ProcessRunner, path: Path, timeout: float = VERSION_TIMEOUT_SECONDS
) -> str:
    """Return adb's version; this neither starts adb's server nor needs a device."""
    output = await runner.run(path, ["version"], tool="adb", command="version", timeout=timeout)
    match = re.match(r"Android Debug Bridge version (\S+)", output)
    if match is None:
        raise ToolExecutionError("adb version output could not be parsed")
    return match.group(1)


async def list_devices(runner: ProcessRunner, path: Path) -> list[Device]:
    """List the attached devices by serial, starting adb's server if needed."""
    output = await runner.run(
        path,
        ["devices", "-l"],
        tool="adb",
        command="devices",
        timeout=LIST_TIMEOUT_SECONDS,
    )
    devices, _details = await describe_devices(runner, path, parse_devices(output))
    return devices


def parse_devices(output: str) -> list[AttachedDevice]:
    """Parse the output of `adb devices -l`."""
    lines = [line.strip() for line in output.splitlines()]
    if _LIST_HEADER not in lines:
        raise ToolExecutionError("adb devices output could not be parsed")
    return parse_device_lines(lines[lines.index(_LIST_HEADER) + 1 :])


def parse_device_lines(lines: Iterable[str]) -> list[AttachedDevice]:
    """Parse device lines as `adb devices -l` and `adb track-devices -l` write them."""
    devices = (_parse_device(line.strip()) for line in lines if line.strip())
    return [device for device in devices if device is not None]


async def read_android_version(runner: ProcessRunner, path: Path, serial: str) -> AndroidVersion:
    """Return the Android version of a ready device; raises `ToolError` when it can't."""
    output = await runner.run(
        path,
        ["-s", serial, "shell", *_ANDROID_VERSION_COMMAND],
        tool="adb",
        command="Android version",
        timeout=ANDROID_VERSION_TIMEOUT_SECONDS,
    )
    match = _ANDROID_VERSION.fullmatch(output.strip())
    if match is None:
        raise ToolExecutionError("adb Android version output could not be parsed")
    return AndroidVersion(release=match[2].strip(), api_level=int(match[1]))


async def describe_devices(
    runner: ProcessRunner,
    path: Path,
    attached: Iterable[AttachedDevice],
    known: Mapping[str, DeviceDetails] | None = None,
) -> tuple[list[Device], dict[str, DeviceDetails]]:
    """Add names and Android versions to the devices, and sort them by serial.

    `known` holds details already read from ready devices, by serial; they are not read
    again. The result holds those read this time and before, for ready devices only.
    """
    known = known or {}
    by_serial = sorted(attached, key=lambda device: device.serial)
    ready = [device.serial for device in by_serial if device.state is DeviceState.READY]
    found = await asyncio.gather(
        *(
            _complete_details(runner, path, serial, known.get(serial, DeviceDetails()))
            for serial in ready
        )
    )
    details = dict(zip(ready, found, strict=True))
    devices = [_describe(device, details.get(device.serial)) for device in by_serial]
    return devices, details


def _parse_device(line: str) -> AttachedDevice | None:
    match = _DEVICE_LINE.match(line)
    if match is None:
        logger.warning("skipped a device with an unknown state: %s", line)
        return None
    model = _MODEL.search(match["details"] or "")
    return AttachedDevice(
        serial=match["serial"],
        state=_STATE_BY_ADB_STATE[match["state"]],
        model=model.group(1) if model else None,
    )


def _describe(device: AttachedDevice, details: DeviceDetails | None) -> Device:
    details = details or DeviceDetails()
    return Device(
        name=details.own_name or _fallback_name(device),
        serial=device.serial,
        state=device.state,
        android=details.android,
    )


async def _complete_details(
    runner: ProcessRunner, path: Path, serial: str, known: DeviceDetails
) -> DeviceDetails:
    """Read what isn't known yet, side by side, so that neither delays the other."""

    async def own_name() -> str | None:
        return known.own_name or await _get_own_name(runner, path, serial)

    async def android() -> AndroidVersion | None:
        return known.android or await _get_android_version(runner, path, serial)

    return DeviceDetails(*await asyncio.gather(own_name(), android()))


def _fallback_name(device: AttachedDevice) -> str:
    # adb replaces spaces and other special characters in the model with underscores.
    return (device.model or "").replace("_", " ").strip() or device.serial


async def _get_own_name(runner: ProcessRunner, path: Path, serial: str) -> str | None:
    """Return the name set on the device, or None when it is unset or can't be read."""
    try:
        output = await runner.run(
            path,
            ["-s", serial, "shell", "settings", "get", "global", "device_name"],
            tool="adb",
            command="device name",
            timeout=NAME_TIMEOUT_SECONDS,
        )
    except ToolError as exc:
        logger.info("using the model as device name: %s", exc)
        return None
    name = output.strip()
    # `settings get` prints "null" for a setting that isn't set.
    return None if name in ("", "null") else name


async def _get_android_version(
    runner: ProcessRunner, path: Path, serial: str
) -> AndroidVersion | None:
    try:
        return await read_android_version(runner, path, serial)
    except ToolError as exc:
        logger.info("the Android version of a device is unknown: %s", exc)
        return None
