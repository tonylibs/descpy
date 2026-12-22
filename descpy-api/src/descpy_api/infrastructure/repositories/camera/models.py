from sqlalchemy.orm import Mapped, mapped_column

from descpy_api.infrastructure.core.orm import OrmBase


class CameraSettingsModel(OrmBase):
    """Single-row table (`id = 1`) holding the last-used Camera settings."""

    __tablename__ = "camera_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    facing: Mapped[str]
    quality: Mapped[str]
    rotation: Mapped[int]
    microphone: Mapped[bool]
