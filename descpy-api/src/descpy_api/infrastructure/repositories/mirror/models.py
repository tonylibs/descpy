from sqlalchemy.orm import Mapped, mapped_column

from descpy_api.infrastructure.core.orm import OrmBase


class MirrorSettingsModel(OrmBase):
    """Single-row table (`id = 1`) holding the last-used Mirror settings."""

    __tablename__ = "mirror_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_id: Mapped[int]
    quality: Mapped[str]
    audio: Mapped[bool]
    phone_screen: Mapped[str]
    window_mode: Mapped[str]
