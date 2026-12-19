from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase


class OrmBase(DeclarativeBase):
    """Base class of every table model."""

    # SQLite can only change a constraint by name, so each one needs a predictable name.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
