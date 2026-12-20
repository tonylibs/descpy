from collections.abc import Mapping
from typing import Protocol


class ChoiceStore(Protocol):
    """Keeps the values last used for each feature. Both raise `StorageError` on failure."""

    async def load(self, feature_id: str) -> dict[str, str]:
        """Return the saved values by option id. They may be outdated."""
        ...

    async def save(self, feature_id: str, values: Mapping[str, str]) -> None:
        """Replace all saved values of the feature."""
        ...
