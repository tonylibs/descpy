from collections.abc import Iterable
from typing import Protocol

from descpy_api.domain.apps.entities import DeviceApp


class AppLister(Protocol):
    async def list_apps(self, serial: str) -> list[DeviceApp]:
        """Return the apps of a device that can be opened; raises `ToolError` when it can't."""
        ...


class KnownApps(Protocol):
    """Remembers which packages the last app list of each device had."""

    def replace(self, serial: str, packages: Iterable[str]) -> None:
        """Remember the packages of a device's new list instead of those of its old one."""
        ...

    def has(self, serial: str, package: str) -> bool:
        """Whether the last list of this device had the package."""
        ...
