from sqlalchemy.orm import Session

from descpy_api.domain.mirror.entities import MirrorSettings
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.mirror.models import MirrorSettingsModel

_ROW_ID = 1


class MirrorSettingsRepository:
    """Keeps the last-used Mirror settings in the app's SQLite database."""

    def __init__(self, storage: SqliteBase) -> None:
        self._storage = storage

    async def load(self) -> MirrorSettings | None:
        def read(session: Session) -> MirrorSettings | None:
            row = session.get(MirrorSettingsModel, _ROW_ID)
            if row is None:
                return None
            return MirrorSettings.from_stored(
                display_id=row.display_id,
                quality=row.quality,
                audio=row.audio,
                phone_screen=row.phone_screen,
                window_mode=row.window_mode,
            )

        return await self._storage.run(read)

    async def save(self, settings: MirrorSettings) -> None:
        def upsert(session: Session) -> None:
            session.merge(
                MirrorSettingsModel(
                    id=_ROW_ID,
                    display_id=settings.display_id,
                    quality=settings.quality.value,
                    audio=settings.audio,
                    phone_screen=settings.phone_screen.value,
                    window_mode=settings.window_mode.value,
                )
            )

        await self._storage.run(upsert)
