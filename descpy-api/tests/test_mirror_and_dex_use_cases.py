"""Use-case unit tests for Mirror, Dex, and device displays using in-memory fakes."""

import pytest

from descpy_api.application.devices.list_displays import ListDisplays
from descpy_api.application.dex.get_settings import GetDexSettings
from descpy_api.application.dex.run_dex import RunDex
from descpy_api.application.mirror.get_settings import GetMirrorSettings
from descpy_api.application.mirror.run_mirror import RunMirror
from descpy_api.domain.dex.entities import DexOnClose, DexResolution, DexSettings
from descpy_api.domain.errors import StorageError, ToolUnavailableError
from descpy_api.domain.mirror.entities import MirrorQuality, MirrorSettings, PhoneScreen
from descpy_api.domain.scrcpy.entities import Display, WindowMode
from descpy_api.domain.scrcpy.options import ScrcpyOptions

SERIAL = "1A2B3C4D"


class FakeStore[T]:
    def __init__(self, initial: T | None = None, *, fail_save: bool = False) -> None:
        self.saved: T | None = initial
        self.fail_save = fail_save
        self.events: list[str] = []

    async def load(self) -> T | None:
        return self.saved

    async def save(self, settings: T) -> None:
        self.events.append("save")
        if self.fail_save:
            raise StorageError("disk full")
        self.saved = settings


class FakeLauncher:
    def __init__(self, *, fail: bool = False, events: list[str] | None = None) -> None:
        self.launched: list[ScrcpyOptions] = []
        self.fail = fail
        self.events = events if events is not None else []

    async def launch(self, options: ScrcpyOptions) -> None:
        self.events.append("launch")
        if self.fail:
            raise ToolUnavailableError("scrcpy missing")
        self.launched.append(options)


class FakeDisplayLister:
    def __init__(self, displays: list[Display]) -> None:
        self.displays = displays
        self.requested: list[str] = []

    async def list_displays(self, serial: str) -> list[Display]:
        self.requested.append(serial)
        return self.displays


# Get settings


@pytest.mark.anyio
async def test_get_mirror_settings_returns_defaults_when_empty():
    assert await GetMirrorSettings(FakeStore[MirrorSettings]()).execute() == MirrorSettings()


@pytest.mark.anyio
async def test_get_mirror_settings_returns_saved_values():
    saved = MirrorSettings(display_id=2, quality=MirrorQuality.LOW, audio=False)
    assert await GetMirrorSettings(FakeStore(saved)).execute() == saved


@pytest.mark.anyio
async def test_get_dex_settings_returns_defaults_when_empty():
    assert await GetDexSettings(FakeStore[DexSettings]()).execute() == DexSettings()


@pytest.mark.anyio
async def test_get_dex_settings_returns_saved_values():
    saved = DexSettings(resolution=DexResolution.QHD, on_close=DexOnClose.CLOSE)
    assert await GetDexSettings(FakeStore(saved)).execute() == saved


# Run Mirror


@pytest.mark.anyio
async def test_run_mirror_launches_before_saving():
    store = FakeStore[MirrorSettings]()
    launcher = FakeLauncher(events=store.events)
    settings = MirrorSettings(
        display_id=2,
        quality=MirrorQuality.BEST,
        audio=False,
        phone_screen=PhoneScreen.OFF,
        window_mode=WindowMode.FULLSCREEN,
    )

    await RunMirror(launcher, store).execute(SERIAL, settings)

    assert store.events == ["launch", "save"]
    assert launcher.launched == [settings.to_profiler().to_scrcpy_options(SERIAL)]
    assert store.saved == settings


@pytest.mark.anyio
async def test_run_mirror_does_not_save_when_launch_fails():
    previous = MirrorSettings(quality=MirrorQuality.LOW)
    store = FakeStore(previous)
    launcher = FakeLauncher(fail=True, events=store.events)

    with pytest.raises(ToolUnavailableError):
        await RunMirror(launcher, store).execute(SERIAL, MirrorSettings(quality=MirrorQuality.BEST))

    assert store.events == ["launch"]
    assert store.saved == previous


@pytest.mark.anyio
async def test_run_mirror_logs_and_succeeds_when_save_fails(caplog):
    store = FakeStore[MirrorSettings](fail_save=True)
    launcher = FakeLauncher(events=store.events)

    await RunMirror(launcher, store).execute(SERIAL, MirrorSettings())

    assert len(launcher.launched) == 1
    assert "could not save the settings of mirror" in caplog.text


# Run Dex


@pytest.mark.anyio
async def test_run_dex_launches_before_saving():
    store = FakeStore[DexSettings]()
    launcher = FakeLauncher(events=store.events)
    settings = DexSettings(
        resolution=DexResolution.HD,
        on_close=DexOnClose.CLOSE,
        audio=False,
        window_mode=WindowMode.ALWAYS_ON_TOP,
    )

    await RunDex(launcher, store).execute(SERIAL, settings)

    assert store.events == ["launch", "save"]
    assert launcher.launched == [settings.to_profiler().to_scrcpy_options(SERIAL)]
    assert store.saved == settings


@pytest.mark.anyio
async def test_run_dex_does_not_save_when_launch_fails():
    previous = DexSettings(resolution=DexResolution.HD)
    store = FakeStore(previous)
    launcher = FakeLauncher(fail=True, events=store.events)

    with pytest.raises(ToolUnavailableError):
        await RunDex(launcher, store).execute(SERIAL, DexSettings(resolution=DexResolution.QHD))

    assert store.events == ["launch"]
    assert store.saved == previous


@pytest.mark.anyio
async def test_run_dex_logs_and_succeeds_when_save_fails(caplog):
    store = FakeStore[DexSettings](fail_save=True)
    launcher = FakeLauncher(events=store.events)

    await RunDex(launcher, store).execute(SERIAL, DexSettings())

    assert len(launcher.launched) == 1
    assert "could not save the settings of dex" in caplog.text


# ListDisplays


@pytest.mark.anyio
async def test_list_displays_sorts_by_ascending_id():
    lister = FakeDisplayLister([Display(3, None), Display(0, "1080x2400"), Display(2, "1280x720")])
    result = await ListDisplays(lister).execute(SERIAL)
    assert lister.requested == [SERIAL]
    assert result == [Display(0, "1080x2400"), Display(2, "1280x720"), Display(3, None)]
