from dataclasses import dataclass
from enum import StrEnum


class DeviceState(StrEnum):
    READY = "ready"
    UNAUTHORIZED = "unauthorized"
    OFFLINE = "offline"


@dataclass(frozen=True)
class AndroidVersion:
    """The release is for people, such as "14" or "8.1.0"; compare the API level."""

    release: str
    api_level: int


@dataclass(frozen=True)
class Device:
    name: str
    serial: str
    state: DeviceState
    # Unknown for a device that isn't ready or didn't answer in time.
    android: AndroidVersion | None = None
