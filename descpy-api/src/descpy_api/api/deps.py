"""Build what the handlers need, for each request, so that settings overrides apply."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from descpy_api.application.camera.get_settings import GetCameraSettings
from descpy_api.application.camera.run_camera import RunCamera
from descpy_api.application.devices.follow_devices import FollowDevices
from descpy_api.application.devices.list_devices import ListDevices
from descpy_api.application.devices.list_displays import ListDisplays
from descpy_api.application.dex.get_settings import GetDexSettings
from descpy_api.application.dex.run_dex import RunDex
from descpy_api.application.mirror.get_settings import GetMirrorSettings
from descpy_api.application.mirror.run_mirror import RunMirror
from descpy_api.application.scrcpy.get_version import GetScrcpyVersion
from descpy_api.config import Settings, get_settings
from descpy_api.infrastructure.adb.devices import AdbDevices
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.repository import CameraSettingsRepository
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter


def get_process_runner(settings: Annotated[Settings, Depends(get_settings)]) -> ProcessRunner:
    return ProcessRunner(settings.tools_manifest)


def provide_get_scrcpy_version(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> GetScrcpyVersion:
    return GetScrcpyVersion(ScrcpyAdapter(runner))


def provide_list_devices(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> ListDevices:
    return ListDevices(AdbDevices(runner))


def provide_follow_devices(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> FollowDevices:
    return FollowDevices(AdbDevices(runner))


def provide_list_displays(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> ListDisplays:
    return ListDisplays(ScrcpyAdapter(runner))


# One object per folder, so that the database is checked and upgraded only once.
_sqlite_base = lru_cache(SqliteBase)


def get_sqlite_base(settings: Annotated[Settings, Depends(get_settings)]) -> SqliteBase:
    return _sqlite_base(settings.data_dir)


def provide_get_mirror_settings(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> GetMirrorSettings:
    return GetMirrorSettings(MirrorSettingsRepository(storage))


def provide_run_mirror(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> RunMirror:
    return RunMirror(ScrcpyAdapter(runner), MirrorSettingsRepository(storage))


def provide_get_dex_settings(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> GetDexSettings:
    return GetDexSettings(DexSettingsRepository(storage))


def provide_run_dex(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> RunDex:
    return RunDex(ScrcpyAdapter(runner), DexSettingsRepository(storage))


def provide_get_camera_settings(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> GetCameraSettings:
    return GetCameraSettings(CameraSettingsRepository(storage))


def provide_run_camera(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> RunCamera:
    return RunCamera(AdbDevices(runner), ScrcpyAdapter(runner), CameraSettingsRepository(storage))
