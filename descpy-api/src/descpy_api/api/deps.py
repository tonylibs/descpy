"""Build what the handlers need, for each request, so that settings overrides apply."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from descpy_api.application.features.list_choices import ListChoices
from descpy_api.application.features.list_features import ListFeatures
from descpy_api.application.features.run_feature import RunFeature
from descpy_api.application.scrcpy.get_version import GetScrcpyVersion
from descpy_api.config import Settings, get_settings
from descpy_api.domain.features.catalogue import FEATURES
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.features.repository import FeatureChoiceRepository
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter


def get_process_runner(settings: Annotated[Settings, Depends(get_settings)]) -> ProcessRunner:
    return ProcessRunner(settings.tools_manifest)


def provide_get_scrcpy_version(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> GetScrcpyVersion:
    return GetScrcpyVersion(ScrcpyAdapter(runner))


# One object per folder, so that the database is checked and upgraded only once.
_sqlite_base = lru_cache(SqliteBase)


def get_sqlite_base(settings: Annotated[Settings, Depends(get_settings)]) -> SqliteBase:
    return _sqlite_base(settings.data_dir)


def provide_list_features(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> ListFeatures:
    return ListFeatures(FEATURES, FeatureChoiceRepository(storage))


def provide_list_choices(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> ListChoices:
    return ListChoices(FEATURES, FeatureChoiceRepository(storage), ScrcpyAdapter(runner))


def provide_run_feature(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> RunFeature:
    return RunFeature(FEATURES, ScrcpyAdapter(runner), FeatureChoiceRepository(storage))
