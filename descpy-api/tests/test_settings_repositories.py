"""Repository tests for `mirror_settings` and `dex_settings` against real SQLite."""

import contextlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from descpy_api.domain.dex.entities import DexOnClose, DexResolution, DexSettings
from descpy_api.domain.mirror.entities import MirrorQuality, MirrorSettings, PhoneScreen
from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.infrastructure import migrations
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository


@pytest.mark.anyio
async def test_load_returns_none_before_first_save(data_dir):
    storage = SqliteBase(data_dir)
    assert await MirrorSettingsRepository(storage).load() is None
    assert await DexSettingsRepository(storage).load() is None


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
    only_0001 = tmp_path / "versions"
    only_0001.mkdir()
    shutil.copy(Path(migrations.__file__).parent / "versions" / "0001_baseline.py", only_0001)
    await SqliteBase(data_dir, versions=only_0001).check()

    upgraded = SqliteBase(data_dir)
    mirror = MirrorSettings(display_id=1, quality=MirrorQuality.BEST)
    await MirrorSettingsRepository(upgraded).save(mirror)
    assert await MirrorSettingsRepository(upgraded).load() == mirror
