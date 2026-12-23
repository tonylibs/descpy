from collections.abc import Iterable, Sequence
from typing import Protocol

from descpy_api.domain.apps.entities import DeviceApp


class AppLister(Protocol):
    async def list_apps(self, serial: str) -> list[DeviceApp]:
        """Return the apps of a device that can be opened; raises `ToolError` when it can't."""
        ...


class AppIconReader(Protocol):
    async def read_icons(self, serial: str, packages: Sequence[str]) -> dict[str, str]:
        """Return available base64 PNG icons; an unsupported device can return none."""
        ...


class KnownApps(Protocol):
    """Remembers the last app list of each device."""

    def replace(self, serial: str, apps: Iterable[DeviceApp]) -> None:
        """Remember the apps of a device's new list instead of those of its old one."""
        ...

    def find(self, serial: str, package: str) -> DeviceApp | None:
        """Return the app with this package from the last list of this device, if it had one."""
        ...
