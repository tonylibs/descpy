"""Build what the handlers need, for each request, so that settings overrides apply."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends

from descpy_api.application.apps.get_app_icons import GetAppIcons
from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.apps.run_app import RunApp
from descpy_api.application.audio.follow_audio import FollowAudio
from descpy_api.application.audio.press_media_button import PressMediaButton
from descpy_api.application.audio.start_audio import StartAudio
from descpy_api.application.audio.stop_audio import StopAudio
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
from descpy_api.application.templates.create_template import CreateTemplate
from descpy_api.application.templates.delete_template import DeleteTemplate
from descpy_api.application.templates.list_templates import ListTemplates
from descpy_api.application.templates.select_template import SelectTemplate
from descpy_api.application.templates.update_template import UpdateTemplate
from descpy_api.config import Settings, get_settings
from descpy_api.infrastructure.adb.app_icons import AdbAppIcons
from descpy_api.infrastructure.adb.devices import AdbDevices
from descpy_api.infrastructure.adb.media_session import AdbMediaControl
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.apps.known_apps import InMemoryKnownApps
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.repositories.camera.repository import CameraSettingsRepository
from descpy_api.infrastructure.repositories.dex.repository import DexSettingsRepository
from descpy_api.infrastructure.repositories.mirror.repository import MirrorSettingsRepository
from descpy_api.infrastructure.repositories.templates.repository import TemplateRepository
from descpy_api.infrastructure.scrcpy.adapter import ScrcpyAdapter
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue


def get_process_runner(settings: Annotated[Settings, Depends(get_settings)]) -> ProcessRunner:
    return ProcessRunner(settings.tools_manifest)


@lru_cache
def _adb_server(tools_manifest: Path | None) -> AdbServer:
    return AdbServer(ProcessRunner(tools_manifest))


# Not in a thread, so that two requests can't each make one.
async def get_adb_server(settings: Annotated[Settings, Depends(get_settings)]) -> AdbServer:
    """Return the same object for each manifest, so that requests start adb's server once."""
    return _adb_server(settings.tools_manifest)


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
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
    starts: Annotated[StartQueue, Depends(get_start_queue)],
    sound: Annotated[PhoneSound, Depends(get_phone_sound)],
) -> ScrcpyAdapter:
    return ScrcpyAdapter(runner, adb_server, starts, sound)


def provide_get_scrcpy_version(
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> GetScrcpyVersion:
    return GetScrcpyVersion(scrcpy)


def provide_list_devices(
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
) -> ListDevices:
    return ListDevices(AdbDevices(adb_server))


def provide_follow_devices(
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
) -> FollowDevices:
    return FollowDevices(AdbDevices(adb_server))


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


def provide_start_audio(
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> StartAudio:
    return StartAudio(AdbDevices(adb_server), scrcpy)


def provide_stop_audio(sound: Annotated[PhoneSound, Depends(get_phone_sound)]) -> StopAudio:
    return StopAudio(sound)


def provide_press_media_button(
    sound: Annotated[PhoneSound, Depends(get_phone_sound)],
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
) -> PressMediaButton:
    return PressMediaButton(sound, AdbMediaControl(adb_server))


def provide_follow_audio(
    sound: Annotated[PhoneSound, Depends(get_phone_sound)],
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
    known: Annotated[InMemoryKnownApps, Depends(get_known_apps)],
    list_apps: Annotated[ListApps, Depends(provide_list_apps)],
) -> FollowAudio:
    return FollowAudio(sound, AdbMediaControl(adb_server), known, list_apps)


# One object per folder, so that the database is checked and upgraded only once.
_sqlite_base = lru_cache(SqliteBase)


def get_sqlite_base(settings: Annotated[Settings, Depends(get_settings)]) -> SqliteBase:
    return _sqlite_base(settings.data_dir)


def get_template_repository(
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> TemplateRepository:
    return TemplateRepository(storage)


def provide_run_app(
    list_apps: Annotated[ListApps, Depends(provide_list_apps)],
    known: Annotated[InMemoryKnownApps, Depends(get_known_apps)],
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunApp:
    return RunApp(list_apps, known, templates, scrcpy)


def provide_list_templates(
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
) -> ListTemplates:
    return ListTemplates(templates)


def provide_create_template(
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
) -> CreateTemplate:
    return CreateTemplate(templates)


def provide_update_template(
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
) -> UpdateTemplate:
    return UpdateTemplate(templates)


def provide_delete_template(
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
) -> DeleteTemplate:
    return DeleteTemplate(templates)


def provide_select_template(
    templates: Annotated[TemplateRepository, Depends(get_template_repository)],
) -> SelectTemplate:
    return SelectTemplate(templates)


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
    adb_server: Annotated[AdbServer, Depends(get_adb_server)],
    scrcpy: Annotated[ScrcpyAdapter, Depends(get_scrcpy_adapter)],
) -> RunCamera:
    return RunCamera(AdbDevices(adb_server), scrcpy, CameraSettingsRepository(storage))
