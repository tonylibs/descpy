"""Repository tests for the Mirror, Dex and Camera settings against real SQLite."""

import contextlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from descpy_api.domain.camera.entities import (
    CameraFacing,
    CameraQuality,
    CameraRotation,
    CameraSettings,
)
from descpy_api.domain.dex.entities import DexOnClose, DexResolution, DexSettings
from descpy_api.domain.mirror.entities import MirrorQuality, MirrorSettings, PhoneScreen
from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.infrastructure import migrations
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.repository import CameraSettingsRepository
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository


def shipped_versions(folder: Path, *names: str) -> Path:
    """Return a folder with only the named shipped migrations."""
    folder.mkdir()
    for name in names:
        shutil.copy(Path(migrations.__file__).parent / "versions" / name, folder)
    return folder


@pytest.mark.anyio
async def test_load_returns_none_before_first_save(data_dir):
    storage = SqliteBase(data_dir)
    assert await MirrorSettingsRepository(storage).load() is None
    assert await DexSettingsRepository(storage).load() is None
    assert await CameraSettingsRepository(storage).load() is None


@pytest.mark.anyio
async def test_mirror_and_dex_save_independently_and_survive_reopen(data_dir):
    storage = SqliteBase(data_dir)
    mirror_repo = MirrorSettingsRepository(storage)
    dex_repo = DexSettingsRepository(storage)

    mirror = MirrorSettings(
        display_id=2,
        quality=MirrorQuality.LOW,
        audio=False,
        phone_screen=PhoneScreen.OFF,
        window_mode=WindowMode.FULLSCREEN,
    )
    dex = DexSettings(
        resolution=DexResolution.QHD,
        on_close=DexOnClose.CLOSE,
        audio=False,
        window_mode=WindowMode.ALWAYS_ON_TOP,
    )

    await mirror_repo.save(mirror)
    assert await dex_repo.load() is None

    await dex_repo.save(dex)

    # Re-open through a fresh SqliteBase instance to verify persistence on disk.
    reopened = SqliteBase(data_dir)
    assert await MirrorSettingsRepository(reopened).load() == mirror
    assert await DexSettingsRepository(reopened).load() == dex

    # Upsert replaces the single row without touching the other feature.
    updated_mirror = MirrorSettings(quality=MirrorQuality.BEST)
    await MirrorSettingsRepository(reopened).save(updated_mirror)
    assert await MirrorSettingsRepository(reopened).load() == updated_mirror
    assert await DexSettingsRepository(reopened).load() == dex


@pytest.mark.anyio
async def test_outdated_stored_values_fall_back_per_field(data_dir):
    storage = SqliteBase(data_dir)
    await storage.check()

    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute(
            "INSERT INTO mirror_settings VALUES (1, -3, 'legacy', 0, 'invalid', 'fullscreen')"
        )
        connection.execute(
            "INSERT INTO dex_settings VALUES (1, '640x480', 'close', 0, 'legacy-window')"
        )
        connection.commit()

    assert await MirrorSettingsRepository(storage).load() == MirrorSettings(
        display_id=0,
        quality=MirrorQuality.BALANCED,
        audio=False,
        phone_screen=PhoneScreen.ON,
        window_mode=WindowMode.FULLSCREEN,
    )
    assert await DexSettingsRepository(storage).load() == DexSettings(
        resolution=DexResolution.FHD,
        on_close=DexOnClose.CLOSE,
        audio=False,
        window_mode=WindowMode.NORMAL,
    )


@pytest.mark.anyio
async def test_upgrades_a_database_at_revision_0001(data_dir, tmp_path):
    versions = shipped_versions(tmp_path / "versions", "0001_baseline.py")
    await SqliteBase(data_dir, versions=versions).check()

    upgraded = SqliteBase(data_dir)
    mirror = MirrorSettings(display_id=1, quality=MirrorQuality.BEST)
    await MirrorSettingsRepository(upgraded).save(mirror)
    assert await MirrorSettingsRepository(upgraded).load() == mirror


CAMERA = CameraSettings(
    facing=CameraFacing.FRONT,
    quality=CameraQuality.HD,
    rotation=CameraRotation.CLOCKWISE,
    microphone=True,
)


@pytest.mark.anyio
async def test_camera_saves_independently_and_survives_reopen(data_dir):
    storage = SqliteBase(data_dir)
    mirror = MirrorSettings(quality=MirrorQuality.LOW)
    await MirrorSettingsRepository(storage).save(mirror)

    await CameraSettingsRepository(storage).save(CameraSettings())
    await CameraSettingsRepository(storage).save(CAMERA)

    reopened = SqliteBase(data_dir)
    assert await CameraSettingsRepository(reopened).load() == CAMERA
    assert await MirrorSettingsRepository(reopened).load() == mirror
    assert await DexSettingsRepository(reopened).load() is None


@pytest.mark.anyio
async def test_outdated_camera_values_fall_back_per_field(data_dir):
    storage = SqliteBase(data_dir)
    await storage.check()
    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute("INSERT INTO camera_settings VALUES (1, 'front', '8K', 45, 1)")
        connection.commit()

    assert await CameraSettingsRepository(storage).load() == CameraSettings(
        facing=CameraFacing.FRONT, microphone=True
    )


@pytest.mark.anyio
async def test_upgrading_from_0002_keeps_mirror_and_dex_settings(data_dir, tmp_path):
    versions = shipped_versions(
        tmp_path / "versions", "0001_baseline.py", "0002_mirror_and_dex_settings.py"
    )
    old = SqliteBase(data_dir, versions=versions)
    mirror = MirrorSettings(display_id=1, quality=MirrorQuality.BEST)
    dex = DexSettings(resolution=DexResolution.QHD)
    await MirrorSettingsRepository(old).save(mirror)
    await DexSettingsRepository(old).save(dex)

    upgraded = SqliteBase(data_dir)
    assert await CameraSettingsRepository(upgraded).load() is None
    await CameraSettingsRepository(upgraded).save(CAMERA)
    assert await CameraSettingsRepository(upgraded).load() == CAMERA
    assert await MirrorSettingsRepository(upgraded).load() == mirror
    assert await DexSettingsRepository(upgraded).load() == dex
