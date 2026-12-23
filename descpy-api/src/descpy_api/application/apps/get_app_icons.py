from collections.abc import Sequence

from descpy_api.domain.apps.ports import AppIconReader, KnownApps


class GetAppIcons:
    """Fetch icons only for awake apps remembered for this device."""

    def __init__(self, icons: AppIconReader, known: KnownApps) -> None:
        self._icons = icons
        self._known = known

    async def execute(self, serial: str, packages: Sequence[str]) -> dict[str, str]:
        available = {
            package: app
            for package in dict.fromkeys(packages)
            if (app := self._known.find(serial, package)) is not None and not app.asleep
        }
        if not available:
            return {}
        icons = await self._icons.read_icons(serial, list(available))
        return {
            package: icon
            for package, icon in icons.items()
            if package in available and self._known.find(serial, package) is available[package]
        }
