from typing import Protocol

from descpy_api.domain.devices.entities import Device


class DeviceLister(Protocol):
    async def list_devices(self) -> list[Device]:
        """Return the attached devices by serial; raises `ToolError` when it can't."""
        ...


class DeviceChanges(Protocol):
    """The attached devices, followed until closed."""

    async def next(self) -> list[Device] | None:
        """Wait for a list that differs from the last one; None once following has ended."""
        ...

    def close(self) -> None:
        """Stop following, which ends a waiting `next` too."""
        ...


class DeviceFollower(Protocol):
    async def follow_devices(self) -> DeviceChanges:
        """Start following and wait for the first list; raises `ToolError` when it can't."""
        ...
