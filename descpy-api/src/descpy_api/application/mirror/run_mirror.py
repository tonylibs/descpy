import logging

from descpy_api.domain.errors import StorageError
from descpy_api.domain.mirror.entities import MirrorSettings
from descpy_api.domain.mirror.ports import MirrorSettingsStore
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher

logger = logging.getLogger(__name__)


class RunMirror:
    """Launch Mirror with typed settings, then remember those settings."""

    def __init__(self, launcher: ScrcpyLauncher, store: MirrorSettingsStore) -> None:
        self._launcher = launcher
        self._store = store

    async def execute(self, serial: str, settings: MirrorSettings) -> None:
        profiler = settings.to_profiler()
        await self._launcher.launch(profiler.to_scrcpy_options(serial))
        try:
            await self._store.save(settings)
        except StorageError:
            # scrcpy is already open; failing now would make the user start it twice.
            logger.warning("could not save the settings of mirror", exc_info=True)
