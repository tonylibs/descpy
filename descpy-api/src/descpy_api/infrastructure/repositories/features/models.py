from sqlalchemy.orm import Mapped, mapped_column

from descpy_api.infrastructure.core.orm import OrmBase


class FeatureChoiceModel(OrmBase):
    """The value last used for an option of a feature. The catalogue may not know it anymore."""

    __tablename__ = "feature_choices"

    feature_id: Mapped[str] = mapped_column(primary_key=True)
    option_id: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]
