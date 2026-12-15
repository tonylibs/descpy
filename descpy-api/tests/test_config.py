import pytest

from descpy_api.config import Settings, get_settings


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_settings_are_cached(monkeypatch):
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)
    assert get_settings() is get_settings()


def test_default_manifest(monkeypatch):
    monkeypatch.delenv("DESCPY_TOOLS_MANIFEST", raising=False)
    assert Settings().tools_manifest is None
    assert get_settings().tools_manifest is None


def test_manifest_from_environment(monkeypatch, tmp_path):
    path = tmp_path / "tools.json"
    monkeypatch.setenv("DESCPY_TOOLS_MANIFEST", str(path))
    assert get_settings().tools_manifest == path
