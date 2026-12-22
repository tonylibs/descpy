from descpy_api.domain.apps.entities import DeviceApp
from descpy_api.domain.apps.ports import AppLister, KnownApps


class ListApps:
    """List the apps of a device by name, sleeping ones last, and remember which ones it has."""

    def __init__(self, apps: AppLister, known: KnownApps) -> None:
        self._apps = apps
        self._known = known

    async def execute(self, serial: str) -> list[DeviceApp]:
        apps = await self._apps.list_apps(serial)
        self._known.replace(serial, (app.package for app in apps))
        return sorted(apps, key=lambda app: (app.asleep, app.name.casefold(), app.package))
