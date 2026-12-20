from sqlalchemy.orm import Session

from descpy_api.domain.dex.entities import DexSettings
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.dex.models import DexSettingsModel

_ROW_ID = 1


class DexSettingsRepository:
    """Keeps the last-used Dex settings in the app's SQLite database."""

    def __init__(self, storage: SqliteBase) -> None:
        self._storage = storage

    async def load(self) -> DexSettings | None:
        def read(session: Session) -> DexSettings | None:
            row = session.get(DexSettingsModel, _ROW_ID)
            if row is None:
                return None
            return DexSettings.from_stored(
                resolution=row.resolution,
                on_close=row.on_close,
                audio=row.audio,
                window_mode=row.window_mode,
            )

        return await self._storage.run(read)

    async def save(self, settings: DexSettings) -> None:
        def upsert(session: Session) -> None:
            session.merge(
                DexSettingsModel(
                    id=_ROW_ID,
                    resolution=settings.resolution.value,
                    on_close=settings.on_close.value,
                    audio=settings.audio,
                    window_mode=settings.window_mode.value,
                )
            )

        await self._storage.run(upsert)
