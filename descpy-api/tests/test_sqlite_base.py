import asyncio
import contextlib
import importlib
import pkgutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from descpy_api.domain.errors import StorageError
from descpy_api.infrastructure import migrations, repositories
from descpy_api.infrastructure.core.orm import OrmBase
from descpy_api.infrastructure.core.sqlite_base import SqliteBase

OPEN_STORAGE = Path(__file__).with_name("open_storage.py")
PROCESSES = 4
BUSY_SECONDS = 0.2

# Each step also writes a row, so that a step that runs twice leaves two.
CREATE_TABLES = """
    op.execute("CREATE TABLE steps (name TEXT NOT NULL)")
    op.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY, name TEXT)")
    op.execute(
        "CREATE TABLE child (id INTEGER PRIMARY KEY,"
        " parent_id INTEGER NOT NULL REFERENCES parent (id) ON DELETE CASCADE)"
    )
    op.execute("INSERT INTO steps VALUES ('0001')")
"""
REBUILD_PARENT = """
    with op.batch_alter_table("parent", recreate="always") as table:
        table.alter_column("name", new_column_name="title")
    op.execute("INSERT INTO steps VALUES ('0002')")
"""
ADD_TABLE = """
    op.execute("CREATE TABLE extra (id INTEGER PRIMARY KEY)")
    op.execute("INSERT INTO steps VALUES ('0003')")
"""
FAIL_HALFWAY = ADD_TABLE + '    raise ValueError("private cause")\n'
BREAK_REFERENCE = '    op.execute("DELETE FROM parent")\n'


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "new" / "data"


@pytest.fixture
def versions(tmp_path):
    """Write migrations with the given bodies, replacing any earlier ones."""
    folder = tmp_path / "versions"
    folder.mkdir()

    def write(*bodies):
        for path in folder.glob("*.py"):
            path.unlink()
        for number, body in enumerate(bodies, start=1):
            previous = f'"{number - 1:04}"' if number > 1 else None
            (folder / f"{number:04}_step.py").write_text(
                "from alembic import op\n\n"
                f'revision = "{number:04}"\ndown_revision = {previous}\n\n\n'
                f"def upgrade():\n{body}"
            )
        return folder

    return write


def query(data_dir, sql):
    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        rows = connection.execute(sql).fetchall()
        connection.commit()
        return rows


def steps(data_dir):
    return [name for (name,) in query(data_dir, "SELECT name FROM steps ORDER BY name")]


def tables(data_dir):
    return {name for (name,) in query(data_dir, "SELECT name FROM sqlite_master")}


def read(session):
    return session.scalar(text("SELECT 7"))


def add_family(session):
    session.execute(text("INSERT INTO parent VALUES (1, 'first')"))
    session.execute(text("INSERT INTO child VALUES (1, 1)"))


# First use


def test_creating_the_object_touches_nothing(data_dir):
    SqliteBase(data_dir)
    assert not data_dir.parent.exists()


@pytest.mark.anyio
async def test_first_use_creates_the_folder_and_the_database(data_dir):
    result = await SqliteBase(data_dir).run(read)
    assert result == 7
    newest = max(path.name[:4] for path in Path(migrations.__file__).parent.glob("versions/0*.py"))
    assert query(data_dir, "SELECT version_num FROM alembic_version") == [(newest,)]


@pytest.mark.anyio
async def test_second_run_applies_nothing(data_dir, versions):
    folder = versions(CREATE_TABLES, REBUILD_PARENT)
    await SqliteBase(data_dir, versions=folder).run(
        lambda session: session.execute(text("INSERT INTO parent VALUES (1, 'kept')"))
    )
    await SqliteBase(data_dir, versions=folder).check()
    assert steps(data_dir) == ["0001", "0002"]
    assert query(data_dir, "SELECT * FROM parent") == [(1, "kept")]


@pytest.mark.anyio
async def test_folder_names_with_special_characters_work(tmp_path):
    folder = tmp_path / "a b%20#;ü"
    await SqliteBase(folder).check()
    assert (folder / "descpy.db").is_file()


# Migrations


@pytest.mark.anyio
async def test_older_database_gets_only_the_missing_steps(data_dir, versions):
    await SqliteBase(data_dir, versions=versions(CREATE_TABLES)).run(add_family)
    await SqliteBase(data_dir, versions=versions(CREATE_TABLES, REBUILD_PARENT, ADD_TABLE)).check()
    assert steps(data_dir) == ["0001", "0002", "0003"]
    assert query(data_dir, "SELECT id, title FROM parent") == [(1, "first")]
    # Rebuilding the parent table must not delete the rows that refer to it.
    assert query(data_dir, "SELECT * FROM child") == [(1, 1)]


@pytest.mark.anyio
async def test_failing_step_is_undone_alone_and_tried_again(data_dir, versions):
    storage = SqliteBase(
        data_dir, versions=versions(CREATE_TABLES, REBUILD_PARENT, FAIL_HALFWAY, ADD_TABLE)
    )
    with pytest.raises(StorageError) as caught:
        await storage.check()
    assert "private cause" not in str(caught.value)
    assert isinstance(caught.value.__cause__, ValueError)
    assert steps(data_dir) == ["0001", "0002"]
    assert "extra" not in tables(data_dir)
    assert query(data_dir, "SELECT version_num FROM alembic_version") == [("0002",)]

    versions(CREATE_TABLES, REBUILD_PARENT, ADD_TABLE)
    await storage.run(read)
    assert steps(data_dir) == ["0001", "0002", "0003"]


@pytest.mark.anyio
async def test_step_that_breaks_a_reference_is_undone(data_dir, versions):
    await SqliteBase(data_dir, versions=versions(CREATE_TABLES)).run(add_family)
    with pytest.raises(StorageError):
        await SqliteBase(data_dir, versions=versions(CREATE_TABLES, BREAK_REFERENCE)).check()
    assert query(data_dir, "SELECT * FROM parent") == [(1, "first")]
    assert query(data_dir, "SELECT version_num FROM alembic_version") == [("0001",)]


@pytest.mark.anyio
async def test_newer_database_is_refused_and_left_alone(data_dir, versions):
    await SqliteBase(data_dir, versions=versions(CREATE_TABLES, ADD_TABLE)).check()
    before = (data_dir / "descpy.db").read_bytes()
    with pytest.raises(StorageError):
        await SqliteBase(data_dir, versions=versions(CREATE_TABLES)).check()
    assert (data_dir / "descpy.db").read_bytes() == before


def test_processes_that_start_together_apply_each_step_once(tmp_path, data_dir, versions):
    folder = versions(CREATE_TABLES, REBUILD_PARENT, ADD_TABLE)
    signals = tmp_path / "signals"
    signals.mkdir()
    command = [sys.executable, str(OPEN_STORAGE), str(data_dir), str(folder), str(signals)]
    children = [
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(PROCESSES)
    ]
    try:
        deadline = time.monotonic() + 60
        while len(list(signals.glob("*.ready"))) < PROCESSES:
            assert time.monotonic() < deadline, "the processes did not start"
            time.sleep(0.01)
        (signals / "go").touch()
        errors = [child.communicate(timeout=60)[1].decode() for child in children]
    finally:
        for child in children:
            child.kill()
            child.wait()
    assert [child.returncode for child in children] == [0] * PROCESSES, errors
    assert steps(data_dir) == ["0001", "0002", "0003"]
    assert query(data_dir, "PRAGMA integrity_check") == [("ok",)]


@pytest.mark.anyio
async def test_shipped_migrations_match_the_models(data_dir):
    """Fails when a model has no migration, or when two branches both added one."""
    # A model is only known once its module is imported.
    for module in pkgutil.walk_packages(repositories.__path__, f"{repositories.__name__}."):
        importlib.import_module(module.name)
    await SqliteBase(data_dir).check()
    engine = create_engine(f"sqlite:///{data_dir / 'descpy.db'}")
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), OrmBase.metadata) == []
    engine.dispose()


# Failures


@pytest.mark.anyio
async def test_folder_that_cannot_be_created(tmp_path):
    (tmp_path / "file").write_text("in the way")
    with pytest.raises(StorageError) as caught:
        await SqliteBase(tmp_path / "file" / "data").run(read)
    assert str(tmp_path) not in str(caught.value)


@pytest.mark.anyio
async def test_read_only_database(data_dir):
    await SqliteBase(data_dir).check()
    path = data_dir / "descpy.db"
    path.chmod(0o444)
    try:
        # Root ignores file permissions, as in a container.
        with contextlib.suppress(PermissionError):
            path.open("r+b").close()
            pytest.skip("this user can write read-only files")
        with pytest.raises(StorageError):
            await SqliteBase(data_dir).check()
    finally:
        path.chmod(0o644)


@pytest.mark.anyio
async def test_damaged_file_is_left_alone(data_dir):
    data_dir.mkdir(parents=True)
    path = data_dir / "descpy.db"
    path.write_bytes(b"not a database" * 500)
    with pytest.raises(StorageError) as caught:
        await SqliteBase(data_dir).check()
    assert "file is not a database" in str(caught.value.__cause__)
    assert path.read_bytes() == b"not a database" * 500


@contextlib.contextmanager
def locked(data_dir):
    with contextlib.closing(
        sqlite3.connect(data_dir / "descpy.db", isolation_level=None)
    ) as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection.rollback


@pytest.mark.anyio
async def test_locked_database_fails_after_a_wait(data_dir):
    storage = SqliteBase(data_dir, busy_timeout=BUSY_SECONDS)
    await storage.check()
    with locked(data_dir):
        for work in (lambda: storage.run(read), storage.check):
            started = time.monotonic()
            with pytest.raises(StorageError):
                await work()
            assert time.monotonic() - started >= BUSY_SECONDS * 0.9
    assert await storage.run(read) == 7


@pytest.mark.anyio
async def test_waiting_for_a_lock_does_not_block_the_event_loop(data_dir):
    storage = SqliteBase(data_dir, busy_timeout=1)
    await storage.check()
    with locked(data_dir):
        waiting = asyncio.create_task(storage.run(read))
        ticks = 0
        while not waiting.done():
            await asyncio.sleep(0.01)
            ticks += 1
        with pytest.raises(StorageError):
            await waiting
    assert ticks > 10


@pytest.mark.anyio
async def test_deleted_database_is_created_again(data_dir, versions):
    storage = SqliteBase(data_dir, versions=versions(CREATE_TABLES))
    await storage.check()
    (data_dir / "descpy.db").unlink()
    await storage.check()
    assert steps(data_dir) == ["0001"]


@pytest.mark.anyio
async def test_failed_work_checks_the_database_again_next_time(data_dir, versions):
    storage = SqliteBase(data_dir, versions=versions(CREATE_TABLES))
    await storage.run(add_family)
    (data_dir / "descpy.db").unlink()
    with pytest.raises(StorageError):
        await storage.run(add_family)
    await storage.run(add_family)
    assert query(data_dir, "SELECT * FROM child") == [(1, 1)]


# Transactions


@pytest.mark.anyio
async def test_references_are_enforced(data_dir, versions):
    storage = SqliteBase(data_dir, versions=versions(CREATE_TABLES))
    with pytest.raises(IntegrityError):
        await storage.run(lambda session: session.execute(text("INSERT INTO child VALUES (1, 9)")))


@pytest.mark.anyio
async def test_failed_work_is_undone(data_dir, versions):
    storage = SqliteBase(data_dir, versions=versions(CREATE_TABLES))

    def fail_after_a_change(session):
        add_family(session)
        raise LookupError

    with pytest.raises(LookupError):
        await storage.run(fail_after_a_change)
    assert query(data_dir, "SELECT * FROM parent") == []


@pytest.mark.anyio
async def test_parallel_read_then_write_loses_no_update(data_dir, versions):
    storage = SqliteBase(data_dir, versions=versions(CREATE_TABLES))
    await storage.run(lambda session: session.execute(text("INSERT INTO parent VALUES (1, '0')")))

    def increment(session):
        value = int(session.scalar(text("SELECT name FROM parent")))
        session.execute(text("UPDATE parent SET name = :name"), {"name": str(value + 1)})

    await asyncio.gather(*(storage.run(increment) for _ in range(20)))
    assert query(data_dir, "SELECT name FROM parent") == [("20",)]


@pytest.mark.anyio
async def test_database_uses_wal(data_dir):
    await SqliteBase(data_dir).check()
    assert query(data_dir, "PRAGMA journal_mode") == [("wal",)]


@pytest.mark.anyio
async def test_switching_to_wal_waits_for_another_process(data_dir):
    data_dir.mkdir(parents=True)
    query(data_dir, "CREATE TABLE other (id INTEGER)")  # a new file isn't in WAL mode yet
    with locked(data_dir) as release:
        checking = asyncio.create_task(SqliteBase(data_dir).check())
        await asyncio.sleep(BUSY_SECONDS)
        assert not checking.done()
        release()
        await checking
    assert query(data_dir, "PRAGMA journal_mode") == [("wal",)]


@pytest.mark.anyio
async def test_no_file_stays_open(data_dir):
    await SqliteBase(data_dir).check()
    assert [path.name for path in data_dir.iterdir()] == ["descpy.db"]
