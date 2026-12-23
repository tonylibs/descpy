"""Build what the handlers need, for each request, so that settings overrides apply."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from descpy_api.application.apps.get_app_icons import GetAppIcons
from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.apps.run_app import RunApp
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
from descpy_api.infrastructure.adb.app_icons import AdbAppIcons
from descpy_api.infrastructure.adb.devices import AdbDevices
from descpy_api.infrastructure.apps.known_apps import InMemoryKnownApps
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.repository import CameraSettingsRepository
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue


def get_process_runner(settings: Annotated[Settings, Depends(get_settings)]) -> ProcessRunner:
    return ProcessRunner(settings.tools_manifest)


# Not made on first use: providers run in threads, so two requests could each make one.
_start_queue = StartQueue()


def get_start_queue() -> StartQueue:
    """Return the same object for every request, so that all starts wait for each other."""
    return _start_queue


_phone_sound = PhoneSound()


def get_phone_sound() -> PhoneSound:
    """Return the same object for every request, so that each phone is heard once."""
    return _phone_sound


def get_scrcpy_adapter(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
    starts: Annotated[StartQueue, Depends(get_start_queue)],
    sound: Annotated[PhoneSound, Depends(get_phone_sound)],
) -> ScrcpyAdapter:
    return ScrcpyAdapter(runner, starts, sound)


def provide_get_scrcpy_version(
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> GetScrcpyVersion:
    return GetScrcpyVersion(scrcpy)


def provide_list_devices(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> ListDevices:
    return ListDevices(AdbDevices(runner))


def provide_follow_devices(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> FollowDevices:
    return FollowDevices(AdbDevices(runner))


def provide_list_displays(
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> ListDisplays:
    return ListDisplays(scrcpy)


@lru_cache
def get_known_apps() -> InMemoryKnownApps:
    """Return the same object for every request, so that a list is remembered."""
    return InMemoryKnownApps()


def provide_list_apps(
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
    known: Annotated[InMemoryKnownApps, Depends(get_known_apps)],
) -> ListApps:
    return ListApps(scrcpy, known)


def provide_get_app_icons(
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
    known: Annotated[InMemoryKnownApps, Depends(get_known_apps)],
) -> GetAppIcons:
    return GetAppIcons(AdbAppIcons(runner), known)


def provide_run_app(
    list_apps: Annotated[ListApps, Depends(provide_list_apps)],
    known: Annotated[InMemoryKnownApps, Depends(get_known_apps)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunApp:
    return RunApp(list_apps, known, scrcpy)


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
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunMirror:
    return RunMirror(scrcpy, MirrorSettingsRepository(storage))


def provide_get_dex_settings(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> GetDexSettings:
    return GetDexSettings(DexSettingsRepository(storage))


def provide_run_dex(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunDex:
    return RunDex(scrcpy, DexSettingsRepository(storage))


def provide_get_camera_settings(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> GetCameraSettings:
    return GetCameraSettings(CameraSettingsRepository(storage))


def provide_run_camera(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunCamera:
    return RunCamera(AdbDevices(runner), scrcpy, CameraSettingsRepository(storage))
