import sqlite3
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from descpy_api.domain.errors import TemplateNameTakenError, TemplateNotFoundError
from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE_ID,
    AppTemplate,
    TemplateList,
    TemplateSettings,
)
from descpy_api.domain.templates.names import NAME_TAKEN, name_key
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.templates.models import (
    AppTemplateModel,
    AppTemplateSelectionModel,
)

_SELECTION_ROW_ID = 1


class TemplateRepository:
    """Keeps user templates and the picked one in the app's SQLite database."""

    def __init__(self, storage: SqliteBase) -> None:
        self._storage = storage

    async def load(self) -> TemplateList:
        def read(session: Session) -> TemplateList:
            rows = session.scalars(select(AppTemplateModel).order_by(AppTemplateModel.id))
            selection = session.get(AppTemplateSelectionModel, _SELECTION_ROW_ID)
            return TemplateList(
                templates=tuple(_to_template(row) for row in rows),
                selected_id=(selection and selection.template_id) or DEFAULT_TEMPLATE_ID,
            )

        return await self._storage.run(read)

    async def get(self, template_id: int) -> AppTemplate:
        return await self._storage.run(lambda session: _to_template(_find(session, template_id)))

    async def add(self, name: str, settings: TemplateSettings) -> AppTemplate:
        def insert(session: Session) -> AppTemplate:
            row = AppTemplateModel(**_columns(name, settings))
            session.add(row)
            session.flush()
            return _to_template(row)

        return await self._write_name(insert)

    async def replace(self, template: AppTemplate) -> None:
        def update(session: Session) -> None:
            row = _find(session, template.id)
            for column, value in _columns(template.name, template.settings).items():
                setattr(row, column, value)

        await self._write_name(update)

    async def delete(self, template_id: int) -> None:
        # The database clears the picked template if it is this one.
        await self._storage.run(lambda session: session.delete(_find(session, template_id)))

    async def select(self, template_id: int) -> None:
        def upsert(session: Session) -> None:
            is_default = template_id == DEFAULT_TEMPLATE_ID
            stored_id = None if is_default else _find(session, template_id).id
            session.merge(AppTemplateSelectionModel(id=_SELECTION_ROW_ID, template_id=stored_id))

        await self._storage.run(upsert)

    async def _write_name[T](self, work: Callable[[Session], T]) -> T:
        try:
            return await self._storage.run(work)
        except IntegrityError as exc:
            # Only the key of the name is unique.
            if _is_unique_violation(exc):
                raise TemplateNameTakenError(NAME_TAKEN) from exc
            raise


def _find(session: Session, template_id: int) -> AppTemplateModel:
    row = session.get(AppTemplateModel, template_id)
    if row is None:
        raise TemplateNotFoundError("there is no such template")
    return row


def _is_unique_violation(exc: IntegrityError) -> bool:
    return (
        isinstance(exc.orig, sqlite3.IntegrityError)
        and exc.orig.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE
    )


def _columns(name: str, settings: TemplateSettings) -> dict[str, object]:
    return {
        "name": name,
        "name_key": name_key(name),
        "starting_size": settings.starting_size.value,
        "on_close": settings.on_close.value,
        "on_open": settings.on_open.value,
        "keyboard": settings.keyboard.value,
        "audio": settings.audio,
        "quality": settings.quality.value,
    }


def _to_template(row: AppTemplateModel) -> AppTemplate:
    return AppTemplate(
        id=row.id,
        name=row.name,
        settings=TemplateSettings.from_stored(
            starting_size=row.starting_size,
            on_close=row.on_close,
            on_open=row.on_open,
            keyboard=row.keyboard,
            audio=row.audio,
            quality=row.quality,
        ),
    )
