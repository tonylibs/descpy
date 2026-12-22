from sqlalchemy.orm import Session

from descpy_api.domain.camera.entities import CameraSettings
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.models import CameraSettingsModel

_ROW_ID = 1


class CameraSettingsRepository:
    """Keeps the last-used Camera settings in the app's SQLite database."""

    def __init__(self, storage: SqliteBase) -> None:
        self._storage = storage

    async def load(self) -> CameraSettings | None:
        def read(session: Session) -> CameraSettings | None:
            row = session.get(CameraSettingsModel, _ROW_ID)
            if row is None:
                return None
            return CameraSettings.from_stored(
                facing=row.facing,
                quality=row.quality,
                rotation=row.rotation,
                microphone=row.microphone,
            )

        return await self._storage.run(read)

    async def save(self, settings: CameraSettings) -> None:
        def upsert(session: Session) -> None:
            session.merge(
                CameraSettingsModel(
                    id=_ROW_ID,
                    facing=settings.facing.value,
                    quality=settings.quality.value,
                    rotation=settings.rotation.value,
                    microphone=settings.microphone,
                )
            )

        await self._storage.run(upsert)
