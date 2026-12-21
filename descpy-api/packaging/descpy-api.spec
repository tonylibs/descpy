# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir spec for the descpy-api Windows sidecar (ADR-0008)."""

from pathlib import Path

ROOT = Path(SPECPATH).parent
SRC = ROOT / "src"
MIGRATIONS = SRC / "descpy_api" / "infrastructure" / "migrations"


def _migration_datas() -> list[tuple[str, str]]:
    """Bundle Alembic migration scripts while skipping __pycache__ artifacts."""
    items: list[tuple[str, str]] = []
    for path in sorted(MIGRATIONS.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        rel_dir = path.parent.relative_to(SRC)
        items.append((str(path), rel_dir.as_posix()))
    return items


a = Analysis(
    [str(SRC / "descpy_api" / "entrypoint.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=_migration_datas(),
    hiddenimports=[
        "alembic",
        "alembic.op",
        "alembic.runtime.migration",
        "alembic.script",
        "anyio._backends._asyncio",
        "descpy_api.infrastructure.core.migrator",
        "descpy_api.infrastructure.core.orm",
        "logging.config",
        "sqlite3",
        "sqlalchemy.dialects.sqlite",
        "sqlalchemy.dialects.sqlite.pysqlite",
        "uvicorn.lifespan",
        "uvicorn.lifespan.off",
        "uvicorn.lifespan.on",
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.asyncio",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.protocols.http.httptools_impl",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="descpy-api",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="descpy-api",
)
