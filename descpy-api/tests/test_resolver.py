import json
from pathlib import Path

import pytest

from descpy_api.config import Settings
from descpy_api.tools.errors import ToolUnavailableError
from descpy_api.tools.resolver import resolve_tool


@pytest.fixture
def forbid_path_lookup(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: pytest.fail("Unexpected PATH fallback"))


@pytest.mark.usefixtures("forbid_path_lookup")
@pytest.mark.parametrize("relative", [False, True], ids=["absolute", "relative"])
def test_manifest_path_is_resolved(tmp_path, relative):
    binary = tmp_path / "scrcpy.exe"
    binary.touch()
    manifest = tmp_path / "tools.json"
    entry_path = binary.name if relative else str(binary)
    manifest.write_text(json.dumps({"scrcpy": {"path": entry_path}, "extra": True}))
    assert resolve_tool("scrcpy", Settings(tools_manifest=manifest)) == binary.resolve()


@pytest.mark.usefixtures("forbid_path_lookup")
@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="file-missing"),
        pytest.param("{", id="invalid-json"),
        pytest.param("[]", id="not-an-object"),
        pytest.param("{}", id="tool-missing"),
        pytest.param('{"scrcpy": null}', id="tool-null"),
        pytest.param('{"scrcpy": {}}', id="path-missing"),
        pytest.param('{"scrcpy": {"path": 1}}', id="path-not-string"),
        pytest.param('{"scrcpy": {"path": ""}}', id="path-empty"),
        pytest.param('{"scrcpy": {"path": "missing.exe"}}', id="binary-missing"),
    ],
)
def test_invalid_manifest_raises_without_path_fallback(tmp_path, content):
    manifest = tmp_path / "tools.json"
    if content is not None:
        manifest.write_text(content)
    with pytest.raises(ToolUnavailableError, match="scrcpy unavailable.*manifest"):
        resolve_tool("scrcpy", Settings(tools_manifest=manifest))


@pytest.mark.usefixtures("forbid_path_lookup")
def test_unresolvable_manifest_binary_path_raises(tmp_path, monkeypatch):
    manifest = tmp_path / "tools.json"
    manifest.write_text(json.dumps({"scrcpy": {"path": "scrcpy.exe"}}))

    def fail_resolve(self, strict=False):
        raise OSError("cannot resolve")

    monkeypatch.setattr(Path, "resolve", fail_resolve)
    with pytest.raises(ToolUnavailableError, match="invalid manifest binary path"):
        resolve_tool("scrcpy", Settings(tools_manifest=manifest))


def test_no_manifest_uses_binary_on_path(tmp_path, monkeypatch):
    binary = tmp_path / "scrcpy.exe"
    binary.touch()
    monkeypatch.setattr("shutil.which", lambda name: str(binary) if name == "scrcpy" else None)
    assert resolve_tool("scrcpy", Settings(tools_manifest=None)) == binary.resolve()


def test_no_manifest_and_not_on_path_raises(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(ToolUnavailableError, match="not found on PATH"):
        resolve_tool("scrcpy", Settings(tools_manifest=None))
