import asyncio
import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from descpy_api.tools.errors import ToolError, ToolExecutionError
from descpy_api.tools.process import run_tool

logger = logging.getLogger(__name__)

VERSION_TIMEOUT_SECONDS = 5.0
# Includes starting adb's background server, which takes about two seconds.
LIST_TIMEOUT_SECONDS = 5.0
NAME_TIMEOUT_SECONDS = 2.0

_LIST_HEADER = "List of devices attached"


class DeviceState(StrEnum):
    READY = "ready"
    UNAUTHORIZED = "unauthorized"
    OFFLINE = "offline"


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


@dataclass(frozen=True)
class AttachedDevice:
    """A device as adb lists it, with the model as adb writes it."""

    serial: str
    state: DeviceState
    model: str | None


@dataclass(frozen=True)
class Device:
    name: str
    serial: str
    state: DeviceState


async def get_adb_version(path: Path, timeout: float = VERSION_TIMEOUT_SECONDS) -> str:
    """Return adb's version; this neither starts adb's server nor needs a device."""
    output = await asyncio.to_thread(
        run_tool, path, ["version"], tool="adb", command="version", timeout=timeout
    )
    match = re.match(r"Android Debug Bridge version (\S+)", output)
    if match is None:
        raise ToolExecutionError("adb version output could not be parsed")
    return match.group(1)


async def list_devices(path: Path) -> list[Device]:
    """List the attached devices by serial, starting adb's server if needed."""
    output = await asyncio.to_thread(
        run_tool,
        path,
        ["devices", "-l"],
        tool="adb",
        command="devices",
        timeout=LIST_TIMEOUT_SECONDS,
    )
    devices, _own_names = await name_devices(path, parse_devices(output))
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


async def name_devices(
    path: Path, attached: Iterable[AttachedDevice], own_names: Mapping[str, str] | None = None
) -> tuple[list[Device], dict[str, str]]:
    """Name the devices and sort them by serial.

    `own_names` holds names already read from ready devices, by serial; they are not read
    again. The result holds the names read this time and before, for ready devices only.
    """
    known = own_names or {}
    by_serial = sorted(attached, key=lambda device: device.serial)
    found = await asyncio.gather(
        *(
            _get_known_or_own_name(path, device.serial, known) if _is_ready(device) else _none()
            for device in by_serial
        )
    )
    devices = [
        Device(name=own_name or _fallback_name(device), serial=device.serial, state=device.state)
        for device, own_name in zip(by_serial, found, strict=True)
    ]
    names = {
        device.serial: own_name
        for device, own_name in zip(by_serial, found, strict=True)
        if own_name is not None
    }
    return devices, names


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


async def _none() -> None:
    return None


async def _get_known_or_own_name(path: Path, serial: str, known: Mapping[str, str]) -> str | None:
    return known.get(serial) or await _get_own_name(path, serial)


def _fallback_name(device: AttachedDevice) -> str:
    # adb replaces spaces and other special characters in the model with underscores.
    return (device.model or "").replace("_", " ").strip() or device.serial


def _is_ready(device: AttachedDevice) -> bool:
    return device.state is DeviceState.READY


async def _get_own_name(path: Path, serial: str) -> str | None:
    """Return the name set on the device, or None when it is unset or can't be read."""
    try:
        output = await asyncio.to_thread(
            run_tool,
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
