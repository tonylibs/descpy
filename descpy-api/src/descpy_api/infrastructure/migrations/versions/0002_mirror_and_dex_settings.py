"""Add dedicated tables for the last-used Mirror and Dex settings."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "mirror_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("display_id", sa.Integer(), nullable=False),
        sa.Column("quality", sa.String(), nullable=False),
        sa.Column("audio", sa.Boolean(), nullable=False),
        sa.Column("phone_screen", sa.String(), nullable=False),
        sa.Column("window_mode", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_mirror_settings"),
    )
    op.create_table(
        "dex_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("resolution", sa.String(), nullable=False),
        sa.Column("on_close", sa.String(), nullable=False),
        sa.Column("audio", sa.Boolean(), nullable=False),
        sa.Column("window_mode", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_dex_settings"),
    )
