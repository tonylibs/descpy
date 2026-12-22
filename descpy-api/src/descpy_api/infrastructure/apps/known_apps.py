from collections.abc import Iterable, Mapping

from descpy_api.domain.apps.entities import DeviceApp


class InMemoryKnownApps:
    """Forgets everything when the sidecar stops, so that no outdated list is kept."""

    def __init__(self) -> None:
        self._apps: dict[str, Mapping[str, DeviceApp]] = {}

    def replace(self, serial: str, apps: Iterable[DeviceApp]) -> None:
        self._apps[serial] = {app.package: app for app in apps}

    def find(self, serial: str, package: str) -> DeviceApp | None:
        return self._apps.get(serial, {}).get(package)
