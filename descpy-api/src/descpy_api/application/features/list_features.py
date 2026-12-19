from collections.abc import Sequence
from dataclasses import dataclass

from descpy_api.domain.features.entities import Feature
from descpy_api.domain.features.ports import ChoiceStore


@dataclass(frozen=True)
class ListedFeature:
    """A feature and the value to fill in for each of its options."""

    feature: Feature
    values: dict[str, str]


class ListFeatures:
    """List the features with the values last used, without contacting a device."""

    def __init__(self, features: Sequence[Feature], store: ChoiceStore) -> None:
        self._features = features
        self._store = store

    async def execute(self) -> list[ListedFeature]:
        return [
            ListedFeature(feature, feature.prefill(await self._store.load(feature.id)))
            for feature in self._features
        ]
