from descpy_api.application.apps.list_apps import ListApps
from descpy_api.domain.apps.options import app_options
from descpy_api.domain.apps.ports import KnownApps
from descpy_api.domain.errors import AppNotFoundError
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher
from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE,
    DEFAULT_TEMPLATE_ID,
    AppTemplate,
)
from descpy_api.domain.templates.ports import TemplateStore


class RunApp:
    """Open an app that the device has in its own window, with a template."""

    def __init__(
        self,
        list_apps: ListApps,
        known: KnownApps,
        templates: TemplateStore,
        launcher: ScrcpyLauncher,
    ) -> None:
        self._list_apps = list_apps
        self._known = known
        self._templates = templates
        self._launcher = launcher

    async def execute(
        self, serial: str, package: str, template_id: int = DEFAULT_TEMPLATE_ID
    ) -> None:
        # First, because it takes no time and an unknown one opens nothing.
        template = await self._find_template(template_id)
        app = self._known.find(serial, package)
        if app is None:
            # Listing takes seconds, so do it only for an app that may be new.
            await self._list_apps.execute(serial)
            app = self._known.find(serial, package)
        if app is None:
            raise AppNotFoundError("the device has no such app")
        await self._launcher.launch(app_options(template.settings, serial, app))

    async def _find_template(self, template_id: int) -> AppTemplate:
        if template_id == DEFAULT_TEMPLATE_ID:
            # Without the store, so that apps still open when the database is broken.
            return DEFAULT_TEMPLATE
        return await self._templates.get(template_id)
