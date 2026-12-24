from descpy_api.domain.devices.entities import AndroidVersion, Device
from descpy_api.infrastructure.adb.adapter import list_devices, read_android_version
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.tracker import DeviceFeed


class AdbDevices:
    """The attached devices, as adb's server reports them."""

    def __init__(self, server: AdbServer) -> None:
        self._server = server

    async def list_devices(self) -> list[Device]:
        return await list_devices(self._server)

    async def read_android_version(self, serial: str) -> AndroidVersion:
        return await read_android_version(self._server, serial)

    async def follow_devices(self) -> DeviceFeed:
        return await DeviceFeed.open(self._server)
