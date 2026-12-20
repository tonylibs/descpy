from sqlalchemy.orm import Mapped, mapped_column

from descpy_api.infrastructure.core.orm import OrmBase


class DexSettingsModel(OrmBase):
    """Single-row table (`id = 1`) holding the last-used Dex settings."""

    __tablename__ = "dex_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    resolution: Mapped[str]
    on_close: Mapped[str]
    audio: Mapped[bool]
    window_mode: Mapped[str]
