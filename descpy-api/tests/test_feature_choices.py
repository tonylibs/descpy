"""Saved choices in a real database."""

import sqlite3
from contextlib import closing

import pytest

from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.features.repository import FeatureChoiceRepository

pytestmark = pytest.mark.anyio


@pytest.fixture
def repository(data_dir):
    return FeatureChoiceRepository(SqliteBase(data_dir))


async def test_nothing_is_saved_at_first(repository):
    assert await repository.load("mirror") == {}


async def test_saving_replaces_the_values_of_one_feature(repository):
    await repository.save("dex", {"audio": "on"})
    await repository.save("mirror", {"audio": "off", "quality": "low"})
    await repository.save("mirror", {"audio": "on", "window": "normal"})
    assert await repository.load("mirror") == {"audio": "on", "window": "normal"}
    assert await repository.load("dex") == {"audio": "on"}


async def test_values_survive_a_restart(repository, data_dir):
    await repository.save("mirror", {"audio": "off"})
    restarted = FeatureChoiceRepository(SqliteBase(data_dir))
    assert await restarted.load("mirror") == {"audio": "off"}


async def test_database_without_the_table_is_upgraded(data_dir, tmp_path):
    first_step = tmp_path / "versions"
    first_step.mkdir()
    (first_step / "0001_baseline.py").write_text(
        'revision = "0001"\ndown_revision = None\n\n\ndef upgrade():\n    pass\n'
    )
    await SqliteBase(data_dir, versions=first_step).check()
    with closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        assert connection.execute("SELECT * FROM alembic_version").fetchall() == [("0001",)]

    repository = FeatureChoiceRepository(SqliteBase(data_dir))
    await repository.save("mirror", {"audio": "off"})
    assert await repository.load("mirror") == {"audio": "off"}
