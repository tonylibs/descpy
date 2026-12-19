import functools
import json
import logging

import pytest

from descpy_api.api.routers import health
from descpy_api.api.routers.health import PROBLEM_BY_ERROR
from descpy_api.config import Settings
from descpy_api.domain.errors import StorageError, ToolError

MISSING = {
    "healthy": False,
    "reason": "A required component is missing or damaged.",
    "hint": "Reinstall descpy, then try again.",
}
NOT_WORKING = {
    "healthy": False,
    "reason": "A required component isn't working.",
    "hint": "Try again. If that doesn't help, reinstall descpy.",
}

STORAGE_NOT_WORKING = {
    "healthy": False,
    "reason": "descpy can't open its saved data.",
    "hint": "Make sure that your disk isn't full, then try again. "
    "If that doesn't help, install the latest version of descpy.",
}


def warnings(caplog):
    return [record for record in caplog.records if record.levelno >= logging.WARNING]


def test_working_tool_is_healthy(client, use_manifest, fake_executable, caplog):
    use_manifest(binary=fake_executable())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"healthy": True, "reason": None, "hint": None}
    assert warnings(caplog) == []


def test_missing_binary_is_unhealthy(client, use_manifest, tmp_path, caplog):
    use_manifest(binary=tmp_path / "missing.exe")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == MISSING
    [record] = warnings(caplog)
    assert "scrcpy unavailable: manifest binary not found" in record.getMessage()


def test_binary_missing_from_path_is_unhealthy(client, use_settings, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    use_settings(Settings(tools_manifest=None))
    assert client.get("/health").json() == MISSING


def test_unstartable_binary_is_unhealthy(client, use_manifest, tmp_path):
    binary = tmp_path / "scrcpy.exe"
    binary.write_text("not an executable")
    use_manifest(binary=binary)
    assert client.get("/health").json() == MISSING


def test_invalid_manifest_is_unhealthy(client, use_manifest):
    use_manifest(content="{")
    assert client.get("/health").json() == MISSING


@pytest.mark.parametrize(
    ("output", "exit_code"),
    [
        pytest.param("private output", 9, id="non-zero-exit"),
        pytest.param("private output", 0, id="unrecognized-output"),
    ],
)
def test_failing_tool_is_unhealthy_without_details(
    client, use_manifest, fake_executable, output, exit_code
):
    binary = fake_executable(output, exit_code=exit_code)
    use_manifest(binary=binary)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == NOT_WORKING
    for detail in ("scrcpy", "adb", binary.name, "9", "private output"):
        assert detail not in response.text


def test_hanging_tool_is_unhealthy(client, use_manifest, fake_executable, monkeypatch):
    short_check = functools.partial(health.get_scrcpy_version, timeout=0.2)
    monkeypatch.setattr(health, "get_scrcpy_version", short_check)
    use_manifest(binary=fake_executable(sleep=True))
    assert client.get("/health").json() == NOT_WORKING


def test_missing_adb_is_unhealthy(client, use_manifest, fake_executable, caplog):
    scrcpy = {"path": str(fake_executable())}
    use_manifest(content=json.dumps({"scrcpy": scrcpy}))
    assert client.get("/health").json() == MISSING
    [record] = warnings(caplog)
    assert "adb unavailable: manifest missing adb.path" in record.getMessage()


@pytest.mark.parametrize(
    "version",
    [
        pytest.param({"output": "private output", "exit_code": 9}, id="non-zero-exit"),
        pytest.param({"output": "private output"}, id="unrecognized-output"),
    ],
)
def test_failing_adb_is_unhealthy_without_details(
    client, use_manifest, fake_executable, fake_adb, version
):
    use_manifest(binary=fake_executable(), adb=fake_adb(version=version))
    response = client.get("/health")
    assert response.json() == NOT_WORKING
    for detail in ("scrcpy", "adb", "9", "private output"):
        assert detail not in response.text


def test_every_tool_error_has_user_facing_text():
    assert set(PROBLEM_BY_ERROR) == {*ToolError.__subclasses__(), StorageError}


def damage_database(data_dir):
    data_dir.mkdir()
    (data_dir / "descpy.db").write_bytes(b"not a database" * 500)


def test_damaged_database_is_unhealthy_without_details(
    client, use_manifest, fake_executable, data_dir, caplog
):
    damage_database(data_dir)
    use_manifest(binary=fake_executable())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == STORAGE_NOT_WORKING
    for detail in ("sqlite", "database", "descpy.db", str(data_dir)):
        assert detail not in response.text.lower()
    [record] = warnings(caplog)
    assert str(data_dir) in record.getMessage()
    assert "file is not a database" in caplog.text


def test_tool_problem_is_reported_before_a_storage_problem(client, use_manifest, data_dir, caplog):
    damage_database(data_dir)
    use_manifest(content="{")
    assert client.get("/health").json() == MISSING
    assert len(warnings(caplog)) == 2


def test_storage_is_healthy_again_once_it_is_repaired(
    client, use_manifest, fake_executable, data_dir
):
    damage_database(data_dir)
    use_manifest(binary=fake_executable())
    assert client.get("/health").json() == STORAGE_NOT_WORKING
    (data_dir / "descpy.db").unlink()
    assert client.get("/health").json()["healthy"] is True


def test_unhealthy_check_logs_the_technical_cause(client, use_manifest, caplog):
    use_manifest(content="{")
    client.get("/health")
    [record] = warnings(caplog)
    assert "scrcpy unavailable: manifest could not be read" in record.getMessage()
    assert "tools.json" in record.getMessage()
    # The formatted log includes the chained JSON error.
    assert "JSONDecodeError" in caplog.text


def test_openapi_documents_health(client):
    schema = client.get("/openapi.json").json()
    responses = schema["paths"]["/health"]["get"]["responses"]
    model_ref = responses["200"]["content"]["application/json"]["schema"]["$ref"]
    model = schema["components"]["schemas"][model_ref.rsplit("/", 1)[-1]]
    assert set(model["required"]) == {"healthy", "reason", "hint"}
    assert model["properties"]["healthy"]["type"] == "boolean"
