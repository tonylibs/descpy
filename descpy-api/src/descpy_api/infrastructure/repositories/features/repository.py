from collections.abc import Mapping

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.features.models import FeatureChoiceModel


class FeatureChoiceRepository:
    """Keeps the values last used for each feature in the app's database."""

    def __init__(self, storage: SqliteBase) -> None:
        self._storage = storage

    async def load(self, feature_id: str) -> dict[str, str]:
        def read(session: Session) -> dict[str, str]:
            query = select(FeatureChoiceModel).where(FeatureChoiceModel.feature_id == feature_id)
            return {row.option_id: row.value for row in session.scalars(query)}

        return await self._storage.run(read)

    async def save(self, feature_id: str, values: Mapping[str, str]) -> None:
        def replace(session: Session) -> None:
            session.execute(
                delete(FeatureChoiceModel).where(FeatureChoiceModel.feature_id == feature_id)
            )
            session.add_all(
                FeatureChoiceModel(feature_id=feature_id, option_id=option_id, value=value)
                for option_id, value in values.items()
            )

        await self._storage.run(replace)
