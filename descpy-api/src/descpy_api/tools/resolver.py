import json
import shutil
from pathlib import Path

from descpy_api.config import Settings
from descpy_api.tools.errors import ToolUnavailableError


def resolve_tool(name: str, settings: Settings) -> Path:
    """Return the absolute path of a tool binary.

    A configured manifest is authoritative: there is no PATH fallback when it is set.
    """
    if settings.tools_manifest is None:
        return _resolve_from_path(name)
    return _resolve_from_manifest(name, settings.tools_manifest)


def _resolve_from_path(name: str) -> Path:
    found = shutil.which(name)
    if found is None:
        raise ToolUnavailableError(f"{name} unavailable: binary not found on PATH")
    return Path(found).resolve()


def _resolve_from_manifest(name: str, manifest: Path) -> Path:
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ToolUnavailableError(
            f"{name} unavailable: manifest could not be read or is invalid JSON"
        ) from exc
    entry = data.get(name) if isinstance(data, dict) else None
    raw_path = entry.get("path") if isinstance(entry, dict) else None
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ToolUnavailableError(f"{name} unavailable: manifest missing {name}.path")

    # Relative paths are relative to the manifest, not the working directory.
    try:
        binary = (manifest.parent / raw_path).resolve()
    except (OSError, ValueError) as exc:
        raise ToolUnavailableError(f"{name} unavailable: invalid manifest binary path") from exc
    if not binary.is_file():
        raise ToolUnavailableError(f"{name} unavailable: manifest binary not found")
    return binary
