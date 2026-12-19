import asyncio
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import URL, Connection, Engine, NullPool, create_engine, event, text
from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from descpy_api.domain.errors import StorageError

DATABASE_NAME = "descpy.db"
BUSY_TIMEOUT_SECONDS = 5.0
WAL_RETRY_SECONDS = 0.02


class SqliteBase:
    """The app's database, which repositories get in their constructor (see ADR-0007).

    Creating the object touches no file. The database is created and upgraded when it is
    first used.
    """

    def __init__(
        self,
        data_dir: Path,
        *,
        versions: Path | None = None,
        busy_timeout: float = BUSY_TIMEOUT_SECONDS,
    ) -> None:
        self._data_dir = data_dir
        self._versions = versions
        path = data_dir / DATABASE_NAME
        # SQLite can't change `foreign_keys` in a transaction, so migrations, which must
        # not enforce them, need their own engine.
        self._migration_engine = _create_engine(path, busy_timeout, foreign_keys=False)
        self._sessions = sessionmaker(_create_engine(path, busy_timeout, foreign_keys=True))
        self._is_prepared = False

    async def run[T](self, work: Callable[[Session], T]) -> T:
        """Return the result of `work`, which runs in a transaction in a worker thread.

        The transaction is undone if `work` raises. Return domain entities from it, not
        ORM objects: the session is closed afterwards. An `IntegrityError` is passed on,
        so that a repository can turn it into a domain error. Cancelling the call doesn't
        stop the thread, so the work may still be stored.
        """
        return await asyncio.to_thread(self._run, work)

    async def check(self) -> None:
        """Raise `StorageError` unless the database is up to date and can be written."""
        await asyncio.to_thread(self._prepare)

    def _run[T](self, work: Callable[[Session], T]) -> T:
        if not self._is_prepared:
            self._prepare()
        try:
            with self._sessions.begin() as session:
                return work(session)
        except (IntegrityError, DataError, ProgrammingError):
            raise
        except DBAPIError as exc:
            # The file may have been deleted or replaced, so look at it again next time.
            self._is_prepared = False
            raise StorageError("storage could not be used") from exc

    def _prepare(self) -> None:
        # Imported here because Alembic is slow to import and most runs need it only once.
        from descpy_api.infrastructure.core.migrator import upgrade

        self._is_prepared = False
        try:
            self._data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            upgrade(self._migration_engine, self._versions)
            with self._sessions.begin() as session:
                # SQLite lets a transaction start on a read-only file, so really write.
                session.execute(text("UPDATE alembic_version SET version_num = version_num"))
        except Exception as exc:  # a migration can fail in any way
            raise StorageError("storage could not be prepared") from exc
        self._is_prepared = True


def _create_engine(path: Path, busy_timeout: float, *, foreign_keys: bool) -> Engine:
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        # Keep no file open between uses, so that the user can move or delete it.
        poolclass=NullPool,
        connect_args={"timeout": busy_timeout},
        # Errors are logged, and the values may be private.
        hide_parameters=True,
    )

    @event.listens_for(engine, "connect")
    def configure(connection: sqlite3.Connection, _record: object) -> None:
        # Python's own transaction handling leaves out schema changes.
        connection.isolation_level = None
        _use_wal(connection, busy_timeout)
        connection.execute(f"PRAGMA foreign_keys = {'ON' if foreign_keys else 'OFF'}")

    @event.listens_for(engine, "begin")
    def begin(connection: Connection) -> None:
        # A plain BEGIN fails at once, without waiting, if another process writes between
        # the first read and the first write.
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def _use_wal(connection: sqlite3.Connection, busy_timeout: float) -> None:
    """Switch to WAL mode; SQLite itself doesn't wait for other processes here."""
    deadline = time.monotonic() + busy_timeout
    while True:
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError as exc:
            # The lowest byte is the main code; SQLITE_BUSY has several variants.
            is_busy = exc.sqlite_errorcode & 0xFF == sqlite3.SQLITE_BUSY
            if not is_busy or time.monotonic() >= deadline:
                raise
            time.sleep(WAL_RETRY_SECONDS)
