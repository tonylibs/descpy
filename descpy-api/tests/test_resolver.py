import json

import pytest

from descpy_api.config import Settings
from descpy_api.tools.errors import ToolUnavailableError
from descpy_api.tools.resolver import resolve_tool


@pytest.mark.parametrize("relative", [False, True])
def test_manifest_path(tmp_path, monkeypatch, relative):
    binary = tmp_path / "scrcpy.exe"
    binary.touch()
    manifest = tmp_path / "tools.json"
    manifest.write_text(
        json.dumps({"scrcpy": {"path": binary.name if relative else str(binary)}, "extra": True})
    )
    monkeypatch.setattr("shutil.which", lambda _: pytest.fail("Unexpected PATH fallback"))
    assert resolve_tool("scrcpy", Settings(tools_manifest=manifest)) == binary.resolve()


@pytest.mark.parametrize(
    "content",
    [
        None,
        "{",
        "{}",
        '{"scrcpy": {}}',
        '{"scrcpy": {"path": "missing.exe"}}',
        "[]",
        '{"scrcpy": null}',
        '{"scrcpy": {"path": 1}}',
        '{"scrcpy": {"path": ""}}',
    ],
)
def test_invalid_manifest(tmp_path, monkeypatch, content):
    manifest = tmp_path / "tools.json"
    if content is not None:
        manifest.write_text(content)
    monkeypatch.setattr("shutil.which", lambda _: pytest.fail("Unexpected PATH fallback"))
    with pytest.raises(ToolUnavailableError, match="scrcpy unavailable.*manifest"):
        resolve_tool("scrcpy", Settings(tools_manifest=manifest))


def test_path_found(tmp_path, monkeypatch):
    binary = tmp_path / "scrcpy.exe"
    binary.touch()
    monkeypatch.setattr("shutil.which", lambda name: str(binary) if name == "scrcpy" else None)
    assert resolve_tool("scrcpy", Settings(tools_manifest=None)) == binary.resolve()


def test_path_missing(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(ToolUnavailableError, match="not found"):
        resolve_tool("scrcpy", Settings(tools_manifest=None))
