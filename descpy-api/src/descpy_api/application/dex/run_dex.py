import logging

from descpy_api.domain.dex.entities import DexSettings
from descpy_api.domain.dex.ports import DexSettingsStore
from descpy_api.domain.errors import StorageError
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher

logger = logging.getLogger(__name__)


class RunDex:
    """Launch Dex with typed settings, then remember those settings."""

    def __init__(self, launcher: ScrcpyLauncher, store: DexSettingsStore) -> None:
        self._launcher = launcher
        self._store = store

    async def execute(self, serial: str, settings: DexSettings) -> None:
        profiler = settings.to_profiler()
        await self._launcher.launch(profiler.to_scrcpy_options(serial))
        try:
            await self._store.save(settings)
        except StorageError:
            # scrcpy is already open; failing now would make the user start it twice.
            logger.warning("could not save the settings of dex", exc_info=True)
