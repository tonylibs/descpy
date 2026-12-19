import platformdirs
import pytest

from descpy_api.config import get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_settings_are_cached(monkeypatch):
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)
    assert get_settings() is get_settings()


def test_manifest_defaults_to_none(monkeypatch):
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)
    assert get_settings().tools_manifest is None


def test_manifest_read_from_environment(monkeypatch, tmp_path):
    path = tmp_path / "tools.json"
    monkeypatch.setenv("DESCPY_TOOLS_MANIFEST", str(path))
    assert get_settings().tools_manifest == path


def test_data_folder_can_be_moved(monkeypatch, tmp_path):
    monkeypatch.setenv("DESCPY_DATA_DIR", str(tmp_path))
    assert get_settings().data_dir == tmp_path


@pytest.mark.parametrize("value", [None, ""])
def test_data_folder_defaults_to_the_app_data_of_the_user(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("DESCPY_DATA_DIR")
    else:
        monkeypatch.setenv("DESCPY_DATA_DIR", value)
    folder = get_settings().data_dir
    assert folder == platformdirs.user_data_path("descpy", appauthor=False)
    assert folder.is_absolute()
    assert folder.name == "descpy"
