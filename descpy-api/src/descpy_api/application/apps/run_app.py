from descpy_api.application.apps.list_apps import ListApps
from descpy_api.domain.apps.options import app_options
from descpy_api.domain.apps.ports import KnownApps
from descpy_api.domain.errors import AppNotFoundError
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher
from descpy_api.domain.templates.entities import DEFAULT_TEMPLATE


class RunApp:
    """Open an app that the device has in its own window, with the Default template."""

    def __init__(self, list_apps: ListApps, known: KnownApps, launcher: ScrcpyLauncher) -> None:
        self._list_apps = list_apps
        self._known = known
        self._launcher = launcher

    async def execute(self, serial: str, package: str) -> None:
        app = self._known.find(serial, package)
        if app is None:
            # Listing takes seconds, so do it only for an app that may be new.
            await self._list_apps.execute(serial)
            app = self._known.find(serial, package)
        if app is None:
            raise AppNotFoundError("the device has no such app")
        await self._launcher.launch(app_options(DEFAULT_TEMPLATE, serial, app))
