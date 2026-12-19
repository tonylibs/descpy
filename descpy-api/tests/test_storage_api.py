"""Storage as the API uses it: settings, errors and what starting the app touches."""

import logging
import sqlite3

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from descpy_api.api.deps import get_sqlite_base
from descpy_api.api.errors import add_error_handlers
from descpy_api.config import Settings, get_settings
from descpy_api.domain.errors import StorageError
from descpy_api.main import app as sidecar


@pytest.fixture
def storing_client(tmp_path):
    """A client of an app with an endpoint that uses storage; the sidecar has none yet."""
    app = FastAPI()
    add_error_handlers(app)
    app.dependency_overrides[get_settings] = lambda: Settings(data_dir=tmp_path / "data")

    @app.get("/stored")
    async def stored(storage=Depends(get_sqlite_base)) -> int:  # noqa: B008
        return await storage.run(lambda session: session.scalar(text("SELECT 7")))

    with TestClient(app) as client:
        yield client


def test_endpoint_uses_the_configured_folder(storing_client, tmp_path):
    assert storing_client.get("/stored").json() == 7
    assert (tmp_path / "data" / "descpy.db").is_file()


def test_storage_failure_is_503_without_details(storing_client, tmp_path, caplog):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "descpy.db").write_bytes(b"not a database" * 500)
    response = storing_client.get("/stored")
    assert response.status_code == 503
    assert response.json() == {"detail": "storage unavailable"}
    [record] = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert record.exc_info is not None
    assert "file is not a database" in caplog.text


def test_sidecar_maps_storage_errors():
    assert StorageError in sidecar.exception_handlers


def test_each_folder_has_one_storage_object(tmp_path):
    first = get_sqlite_base(Settings(data_dir=tmp_path / "a"))
    assert get_sqlite_base(Settings(data_dir=tmp_path / "a")) is first
    assert get_sqlite_base(Settings(data_dir=tmp_path / "b")) is not first


def test_starting_and_reading_the_docs_touches_no_storage(client, data_dir):
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    assert not data_dir.exists()


def test_health_check_prepares_storage(client, data_dir, use_manifest, fake_executable):
    use_manifest(binary=fake_executable())
    assert client.get("/health").json()["healthy"] is True
    with sqlite3.connect(data_dir / "descpy.db") as connection:
        assert connection.execute("SELECT count(*) FROM alembic_version").fetchone() == (1,)
    connection.close()
