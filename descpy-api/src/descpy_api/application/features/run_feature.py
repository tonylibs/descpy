import logging
from collections.abc import Mapping, Sequence

from descpy_api.domain.errors import StorageError
from descpy_api.domain.features.entities import Feature, find_feature
from descpy_api.domain.features.ports import ChoiceStore
from descpy_api.domain.scrcpy.ports import ScrcpyLauncher

logger = logging.getLogger(__name__)


class RunFeature:
    """Start a feature on a device, and remember its values for the next time."""

    def __init__(
        self, features: Sequence[Feature], launcher: ScrcpyLauncher, store: ChoiceStore
    ) -> None:
        self._features = features
        self._launcher = launcher
        self._store = store

    async def execute(self, feature_id: str, serial: str, values: Mapping[str, str]) -> None:
        """Options without a value get their default, not the value last used."""
        feature = find_feature(self._features, feature_id)
        completed = feature.complete(values)
        await self._launcher.launch(feature.build_options(serial, completed))
        try:
            await self._store.save(feature.id, completed)
        except StorageError as exc:
            # The window is already open, and an error would make the user open another.
            logger.error("could not save the choices of %s", feature.id, exc_info=exc)
