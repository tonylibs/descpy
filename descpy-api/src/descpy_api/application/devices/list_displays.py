from descpy_api.domain.scrcpy.entities import Display
from descpy_api.domain.scrcpy.ports import DisplayLister


class ListDisplays:
    """List the active displays of a device, sorted by ascending id (main screen first)."""

    def __init__(self, displays: DisplayLister) -> None:
        self._displays = displays

    async def execute(self, serial: str) -> list[Display]:
        displays = await self._displays.list_displays(serial)
        return sorted(displays, key=lambda display: display.id)
