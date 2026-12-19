"""Bring a database up to date, one migration at a time (see ADR-0007)."""

import threading
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, Engine

MIGRATIONS = Path(__file__).parents[1] / "migrations"

# Alembic keeps the running migration in module globals.
_alembic_lock = threading.Lock()


def upgrade(engine: Engine, versions: Path | None = None) -> None:
    """Apply the missing migrations from `versions`, by default the shipped ones.

    Each transaction of `engine` must lock out other writers from its start, and must not
    enforce foreign keys: rebuilding a table would delete the rows that refer to it.
    """
    config = _config(versions)
    script = ScriptDirectory.from_config(config)
    while True:
        with engine.begin() as connection:
            # Read inside the lock, as another sidecar may have just applied a step.
            current = MigrationContext.configure(connection).get_current_revision()
            missing = list(script.iterate_revisions(script.get_current_head(), current))
            if not missing:
                return
            config.attributes["connection"] = connection
            with _alembic_lock:
                command.upgrade(config, missing[-1].revision)
            _check_references(connection)


def _config(versions: Path | None) -> Config:
    config = Config()
    options = {"script_location": MIGRATIONS}
    if versions is not None:
        options["version_locations"] = versions
    # Without this, Alembic splits a path at spaces and colons.
    config.set_main_option("path_separator", "newline")
    for name, path in options.items():
        config.set_main_option(name, str(path).replace("%", "%%"))
    return config


def _check_references(connection: Connection) -> None:
    broken = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
    if broken:
        tables = sorted({row[0] for row in broken})
        raise ValueError(f"migration left broken references in: {', '.join(tables)}")
