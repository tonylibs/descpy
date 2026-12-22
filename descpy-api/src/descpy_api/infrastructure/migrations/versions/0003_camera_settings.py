"""Add a table for the last-used Camera settings."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.create_table(
        "camera_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("facing", sa.String(), nullable=False),
        sa.Column("quality", sa.String(), nullable=False),
        sa.Column("rotation", sa.Integer(), nullable=False),
        sa.Column("microphone", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_camera_settings"),
    )
