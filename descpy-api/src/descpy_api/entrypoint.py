"""Entrypoint for running the descpy sidecar directly or from a frozen bundle (ADR-0011)."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from descpy_api.config import get_settings
from descpy_api.main import app

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
# After a client resets its connection, uvicorn's default loop on Windows can lose track of
# the closed connection and never stop (python/cpython#160429). No Python 3.13 release fixes
# this. `fastapi dev` with reload already uses the selector loop, which is not affected.
EVENT_LOOP = "asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the descpy sidecar API server.")
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Host interface to bind (default: {DEFAULT_HOST}).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"TCP port to listen on (default: {DEFAULT_PORT}).",
    )
    return parser.parse_args(argv)


def configure_frozen_tools_manifest() -> Path | None:
    """Point DESCPY_TOOLS_MANIFEST at ../tools/tools.json when running frozen without one."""
    if not getattr(sys, "frozen", False):
        return None
    if os.environ.get("DESCPY_TOOLS_MANIFEST", "").strip():
        return None
    candidate = Path(sys.executable).resolve().parent.parent / "tools" / "tools.json"
    if not candidate.is_file():
        return None
    os.environ["DESCPY_TOOLS_MANIFEST"] = str(candidate)
    get_settings.cache_clear()
    return candidate


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    configure_frozen_tools_manifest()
    uvicorn.run(app, host=args.host, port=args.port, reload=False, loop=EVENT_LOOP)


if __name__ == "__main__":
    main()
