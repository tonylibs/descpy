from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from descpy_api.infrastructure.core.orm import OrmBase


class AppTemplateModel(OrmBase):
    """A user template. The built-in one has no row."""

    __tablename__ = "app_templates"
    # An id is never used again, so an old one can't open an app with another template.
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    name_key: Mapped[str] = mapped_column(unique=True)
    starting_size: Mapped[str]
    on_close: Mapped[str]
    on_open: Mapped[str]
    keyboard: Mapped[str]
    audio: Mapped[bool]
    quality: Mapped[str]


class AppTemplateSelectionModel(OrmBase):
    """Single-row table (`id = 1`) with the picked template, or NULL for the built-in one."""

    __tablename__ = "app_template_selection"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("app_templates.id", ondelete="SET NULL")
    )
