"""Add tables for user templates and for the picked one."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.create_table(
        "app_templates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("name_key", sa.String(), nullable=False),
        sa.Column("starting_size", sa.String(), nullable=False),
        sa.Column("on_close", sa.String(), nullable=False),
        sa.Column("on_open", sa.String(), nullable=False),
        sa.Column("keyboard", sa.String(), nullable=False),
        sa.Column("audio", sa.Boolean(), nullable=False),
        sa.Column("quality", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_app_templates"),
        sa.UniqueConstraint("name_key", name="uq_app_templates_name_key"),
        # Otherwise a new template could get the id of a deleted one.
        sqlite_autoincrement=True,
    )
    op.create_table(
        "app_template_selection",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_app_template_selection"),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["app_templates.id"],
            name="fk_app_template_selection_template_id_app_templates",
            ondelete="SET NULL",
        ),
    )
