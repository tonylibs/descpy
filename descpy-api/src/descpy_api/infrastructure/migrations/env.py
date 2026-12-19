"""Run by Alembic for every migration; `core/migrator.py` provides the connection."""

from alembic import context

from descpy_api.infrastructure.core.orm import OrmBase

connection = context.config.attributes.get("connection")
if connection is None:
    raise SystemExit("descpy upgrades its database itself; only `alembic revision` is supported.")

context.configure(
    connection=connection,
    target_metadata=OrmBase.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
