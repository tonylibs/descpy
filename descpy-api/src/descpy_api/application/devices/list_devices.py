from descpy_api.domain.devices.entities import Device
from descpy_api.domain.devices.ports import DeviceLister


class ListDevices:
    """List the attached devices, including those that can't be mirrored yet."""

    def __init__(self, devices: DeviceLister) -> None:
        self._devices = devices

    async def execute(self) -> list[Device]:
        return await self._devices.list_devices()
