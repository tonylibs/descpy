"""Repository tests for user templates against real SQLite."""

import asyncio
import contextlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from descpy_api.domain.camera.entities import CameraFacing, CameraSettings
from descpy_api.domain.dex.entities import DexResolution, DexSettings
from descpy_api.domain.errors import TemplateNameTakenError, TemplateNotFoundError
from descpy_api.domain.mirror.entities import MirrorQuality, MirrorSettings
from descpy_api.domain.templates.entities import (
    AppTemplate,
    Keyboard,
    OnClose,
    OnOpen,
    StartingSize,
    TemplateList,
    TemplateQuality,
    TemplateSettings,
)
from descpy_api.infrastructure import migrations
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.repository import CameraSettingsRepository
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository
from descpy_api.infrastructure.repositories.templates.repository import TemplateRepository

pytestmark = pytest.mark.anyio

QUIET = TemplateSettings(audio=False)
EVERY_CHOICE_CHANGED = TemplateSettings(
    starting_size=StartingSize.FHD,
    on_close=OnClose.MOVE,
    on_open=OnOpen.RESTART,
    keyboard=Keyboard.WINDOW,
    audio=False,
    quality=TemplateQuality.LOW,
)


@pytest.fixture
def repository(data_dir):
    return TemplateRepository(SqliteBase(data_dir))


async def test_starts_empty_with_default_picked(repository):
    assert await repository.load() == TemplateList((), 0)


async def test_templates_survive_reopening_in_the_order_of_their_creation(repository, data_dir):
    work = await repository.add("Work chat", QUIET)
    big = await repository.add("Big browser", EVERY_CHOICE_CHANGED)
    await repository.select(big.id)
    # Changing one doesn't move it.
    changed = AppTemplate(work.id, "Zoo", EVERY_CHOICE_CHANGED)
    await repository.replace(changed)

    reopened = TemplateRepository(SqliteBase(data_dir))
    assert await reopened.load() == TemplateList((changed, big), big.id)
    assert await reopened.get(big.id) == AppTemplate(big.id, "Big browser", EVERY_CHOICE_CHANGED)


async def test_an_id_is_never_used_again(repository):
    first = await repository.add("First", QUIET)
    second = await repository.add("Second", QUIET)
    assert (first.id, second.id) == (1, 2)
    await repository.delete(second.id)
    await repository.delete(first.id)
    assert (await repository.add("Third", QUIET)).id == 3


async def test_a_name_is_taken_in_any_case(repository):
    work = await repository.add("Work chat", QUIET)
    big = await repository.add("Big browser", QUIET)
    with pytest.raises(TemplateNameTakenError):
        await repository.add("work CHAT", QUIET)
    with pytest.raises(TemplateNameTakenError):
        await repository.replace(AppTemplate(big.id, "WORK chat", EVERY_CHOICE_CHANGED))
    assert await repository.load() == TemplateList((work, big), 0)


async def test_a_template_keeps_its_own_name(repository):
    work = await repository.add("Work chat", QUIET)
    renamed = AppTemplate(work.id, "WORK chat", EVERY_CHOICE_CHANGED)
    await repository.replace(renamed)
    assert await repository.get(work.id) == renamed


async def test_the_name_of_a_deleted_template_is_free(repository):
    work = await repository.add("Work chat", QUIET)
    await repository.delete(work.id)
    assert (await repository.add("Work chat", QUIET)).name == "Work chat"


async def test_two_writers_cannot_both_take_a_name(data_dir):
    # Each has its own connection, as two processes would.
    repositories = [TemplateRepository(SqliteBase(data_dir)) for _ in range(2)]
    await repositories[0].load()
    results = await asyncio.gather(
        *(repository.add("Work chat", QUIET) for repository in repositories),
        return_exceptions=True,
    )
    assert sorted(type(result).__name__ for result in results) == [
        "AppTemplate",
        "TemplateNameTakenError",
    ]
    assert len((await repositories[0].load()).templates) == 1


async def test_deleting_the_picked_template_picks_default(repository):
    work = await repository.add("Work chat", QUIET)
    big = await repository.add("Big browser", QUIET)
    await repository.select(work.id)
    await repository.delete(big.id)
    assert (await repository.load()).selected_id == work.id
    await repository.delete(work.id)
    assert await repository.load() == TemplateList((), 0)


async def test_default_can_be_picked_again(repository):
    work = await repository.add("Work chat", QUIET)
    await repository.select(work.id)
    await repository.select(0)
    assert (await repository.load()).selected_id == 0


async def test_an_unknown_id_changes_nothing(repository):
    work = await repository.add("Work chat", QUIET)
    await repository.select(work.id)
    for call in (
        repository.get(9),
        repository.replace(AppTemplate(9, "Other", QUIET)),
        repository.delete(9),
        repository.select(9),
    ):
        with pytest.raises(TemplateNotFoundError):
            await call
    assert await repository.load() == TemplateList((work,), work.id)


async def test_outdated_choices_fall_back_per_field(repository, data_dir):
    work = await repository.add("Work chat", EVERY_CHOICE_CHANGED)
    with contextlib.closing(sqlite3.connect(data_dir / "descpy.db")) as connection:
        connection.execute("UPDATE app_templates SET starting_size = '8K', keyboard = 'none'")
        connection.commit()
    expected = TemplateSettings(
        on_close=OnClose.MOVE, on_open=OnOpen.RESTART, audio=False, quality=TemplateQuality.LOW
    )
    assert (await repository.get(work.id)).settings == expected
    [listed] = (await repository.load()).templates
    assert listed.settings == expected


async def test_upgrading_from_0003_keeps_all_settings(data_dir, tmp_path):
    versions = tmp_path / "versions"
    versions.mkdir()
    for name in (
        "0001_baseline.py",
        "0002_mirror_and_dex_settings.py",
        "0003_camera_settings.py",
    ):
        shutil.copy(Path(migrations.__file__).parent / "versions" / name, versions)
    old = SqliteBase(data_dir, versions=versions)
    mirror = MirrorSettings(quality=MirrorQuality.BEST)
    dex = DexSettings(resolution=DexResolution.QHD)
    camera = CameraSettings(facing=CameraFacing.FRONT)
    await MirrorSettingsRepository(old).save(mirror)
    await DexSettingsRepository(old).save(dex)
    await CameraSettingsRepository(old).save(camera)

    upgraded = SqliteBase(data_dir)
    work = await TemplateRepository(upgraded).add("Work chat", QUIET)
    assert await TemplateRepository(upgraded).load() == TemplateList((work,), 0)
    assert await MirrorSettingsRepository(upgraded).load() == mirror
    assert await DexSettingsRepository(upgraded).load() == dex
    assert await CameraSettingsRepository(upgraded).load() == camera
