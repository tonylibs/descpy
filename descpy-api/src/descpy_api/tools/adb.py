import asyncio
import logging
import re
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
    """List the attached devices in adb's order, starting adb's server if needed."""
    output = await asyncio.to_thread(
        run_tool,
        path,
        ["devices", "-l"],
        tool="adb",
        command="devices",
        timeout=LIST_TIMEOUT_SECONDS,
    )
    attached = parse_devices(output)
    names = await asyncio.gather(*(_get_name(path, device) for device in attached))
    return [
        Device(name=name, serial=device.serial, state=device.state)
        for device, name in zip(attached, names, strict=True)
    ]


def parse_devices(output: str) -> list[AttachedDevice]:
    """Parse the output of `adb devices -l`."""
    lines = [line.strip() for line in output.splitlines()]
    if _LIST_HEADER not in lines:
        raise ToolExecutionError("adb devices output could not be parsed")
    device_lines = [line for line in lines[lines.index(_LIST_HEADER) + 1 :] if line]
    devices = (_parse_device(line) for line in device_lines)
    return [device for device in devices if device is not None]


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


async def _get_name(path: Path, device: AttachedDevice) -> str:
    own_name = await _get_own_name(path, device.serial) if _is_ready(device) else None
    if own_name is not None:
        return own_name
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
