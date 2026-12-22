"""Use-case unit tests for listing and following devices, using in-memory fakes."""

import pytest

from descpy_api.application.devices.follow_devices import FollowDevices
from descpy_api.application.devices.list_devices import ListDevices
from descpy_api.domain.devices.entities import Device, DeviceState
from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError

PIXEL = Device(name="Pixel 8", serial="1A2B3C4D", state=DeviceState.READY)


class FakeDevices:
    """Lists and follows the given devices, or fails with the given error."""

    def __init__(self, devices: list[Device], error: Exception | None = None) -> None:
        self.changes = FakeChanges([devices])
        self._devices = devices
        self._error = error

    async def list_devices(self) -> list[Device]:
        if self._error:
            raise self._error
        return self._devices

    async def follow_devices(self) -> "FakeChanges":
        if self._error:
            raise self._error
        return self.changes


class FakeChanges:
    def __init__(self, lists: list[list[Device]]) -> None:
        self._lists = lists

    async def next(self) -> list[Device] | None:
        return self._lists.pop(0) if self._lists else None

    def close(self) -> None:
        self._lists = []


@pytest.mark.anyio
async def test_lists_the_devices():
    assert await ListDevices(FakeDevices([PIXEL])).execute() == [PIXEL]


@pytest.mark.anyio
async def test_follows_the_devices():
    devices = FakeDevices([PIXEL])
    changes = await FollowDevices(devices).execute()
    assert changes is devices.changes
    assert await changes.next() == [PIXEL]
    assert await changes.next() is None


@pytest.mark.anyio
@pytest.mark.parametrize("error", [ToolUnavailableError("no adb"), ToolExecutionError("failed")])
async def test_passes_failures_on(error):
    devices = FakeDevices([], error)
    with pytest.raises(type(error)):
        await ListDevices(devices).execute()
    with pytest.raises(type(error)):
        await FollowDevices(devices).execute()
