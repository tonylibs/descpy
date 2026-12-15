import json
import shutil
from pathlib import Path

from descpy_api.config import Settings
from descpy_api.tools.errors import ToolUnavailableError


def resolve_tool(name: str, settings: Settings) -> Path:
    manifest = settings.tools_manifest
    if manifest is None:
        found = shutil.which(name)
        if found is None:
            raise ToolUnavailableError(f"{name} unavailable: binary not found on PATH")
        return Path(found).resolve()

    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ToolUnavailableError(
            f"{name} unavailable: manifest could not be read or is invalid JSON"
        ) from exc
    entry = data.get(name) if isinstance(data, dict) else None
    path = entry.get("path") if isinstance(entry, dict) else None
    if not isinstance(path, str) or not path.strip():
        raise ToolUnavailableError(f"{name} unavailable: manifest missing {name}.path")
    binary = Path(path)
    if not binary.is_absolute():
        binary = manifest.parent / binary
    try:
        binary = binary.resolve()
    except (OSError, ValueError) as exc:
        raise ToolUnavailableError(f"{name} unavailable: invalid manifest binary path") from exc
    if not binary.is_file():
        raise ToolUnavailableError(f"{name} unavailable: manifest binary not found")
    return binary
