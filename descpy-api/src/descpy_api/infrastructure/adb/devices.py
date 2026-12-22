from descpy_api.domain.devices.entities import AndroidVersion, Device
from descpy_api.infrastructure.adb.adapter import list_devices, read_android_version
from descpy_api.infrastructure.adb.tracker import DeviceFeed
from descpy_api.infrastructure.core.process_runner import ProcessRunner


class AdbDevices:
    """The attached devices, as the adb that the runner finds reports them."""

    def __init__(self, runner: ProcessRunner) -> None:
        self._runner = runner

    async def list_devices(self) -> list[Device]:
        return await list_devices(self._runner, self._runner.resolve("adb"))

    async def read_android_version(self, serial: str) -> AndroidVersion:
        return await read_android_version(self._runner, self._runner.resolve("adb"), serial)

    async def follow_devices(self) -> DeviceFeed:
        return await DeviceFeed.open(self._runner, self._runner.resolve("adb"))
