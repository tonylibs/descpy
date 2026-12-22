from descpy_api.domain.devices.ports import DeviceChanges, DeviceFollower


class FollowDevices:
    """Follow the attached devices; the caller closes the result."""

    def __init__(self, devices: DeviceFollower) -> None:
        self._devices = devices

    async def execute(self) -> DeviceChanges:
        return await self._devices.follow_devices()
