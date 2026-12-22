"""Use-case unit tests for listing and opening apps, using in-memory fakes."""

import pytest

from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.apps.run_app import RunApp
from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.errors import AppNotFoundError, ToolExecutionError
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.templates.entities import DEFAULT_TEMPLATE
from descpy_api.infrastructure.apps.known_apps import InMemoryKnownApps
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

PHONE = "1A2B3C4D"
TABLET = "5E6F7A8B"
CHROME = DeviceApp("Chrome", "com.android.chrome", AppKind.SYSTEM)
ZALO = DeviceApp("Zalo", "com.zing.zalo", AppKind.USER)


class FakeAppLister:
    """Has the apps of each device; a device without an entry fails."""

    def __init__(self, apps: dict[str, list[DeviceApp]]) -> None:
        self.apps = apps
        self.requested: list[str] = []

    async def list_apps(self, serial: str) -> list[DeviceApp]:
        self.requested.append(serial)
        if serial not in self.apps:
            raise ToolExecutionError("scrcpy apps command failed with exit status 1")
        return self.apps[serial]


class FakeLauncher:
    def __init__(self) -> None:
        self.launched: list[ScrcpyOptions] = []

    async def launch(self, options: ScrcpyOptions) -> None:
        self.launched.append(options)


class Setup:
    def __init__(self, apps: dict[str, list[DeviceApp]]) -> None:
        self.lister = FakeAppLister(apps)
        self.launcher = FakeLauncher()
        known = InMemoryKnownApps()
        self.list_apps = ListApps(self.lister, known)
        self.run_app = RunApp(self.list_apps, known, self.launcher)

    @property
    def opened(self) -> list[tuple[str | None, str | None]]:
        return [(options.serial, options.start_app) for options in self.launcher.launched]


# ListApps


@pytest.mark.anyio
async def test_sorts_by_name_without_case_then_by_package():
    apps = [
        DeviceApp("zoo", "a.zoo", AppKind.USER),
        DeviceApp("Clock", "b.clock", AppKind.USER),
        DeviceApp("clock", "a.clock", AppKind.SYSTEM),
        DeviceApp("Alarm", "z.alarm", AppKind.USER),
    ]
    result = await Setup({PHONE: apps}).list_apps.execute(PHONE)
    assert [app.package for app in result] == ["z.alarm", "a.clock", "b.clock", "a.zoo"]


@pytest.mark.anyio
async def test_sorts_sleeping_apps_last():
    asleep = DeviceApp("a.music", "a.music", AppKind.USER, asleep=True)
    result = await Setup({PHONE: [asleep, ZALO, CHROME]}).list_apps.execute(PHONE)
    assert result == [CHROME, ZALO, asleep]


# RunApp


@pytest.mark.anyio
async def test_opens_a_listed_app_without_listing_again():
    setup = Setup({PHONE: [CHROME, ZALO]})
    await setup.list_apps.execute(PHONE)

    await setup.run_app.execute(PHONE, CHROME.package)
    await setup.run_app.execute(PHONE, ZALO.package)

    assert setup.lister.requested == [PHONE]
    assert setup.opened == [(PHONE, CHROME.package), (PHONE, ZALO.package)]


@pytest.mark.anyio
async def test_lists_first_when_the_device_was_never_listed():
    setup = Setup({PHONE: [CHROME]})
    await setup.run_app.execute(PHONE, CHROME.package)
    await setup.run_app.execute(PHONE, CHROME.package)
    assert setup.lister.requested == [PHONE]
    assert setup.opened == [(PHONE, CHROME.package)] * 2


@pytest.mark.anyio
async def test_lists_again_for_an_app_that_was_installed_later():
    setup = Setup({PHONE: [CHROME]})
    await setup.list_apps.execute(PHONE)
    setup.lister.apps[PHONE] = [CHROME, ZALO]
    await setup.run_app.execute(PHONE, ZALO.package)
    assert setup.opened == [(PHONE, ZALO.package)]


@pytest.mark.anyio
async def test_refuses_an_app_that_only_another_device_has():
    setup = Setup({PHONE: [CHROME], TABLET: [ZALO]})
    await setup.list_apps.execute(PHONE)
    await setup.list_apps.execute(TABLET)
    with pytest.raises(AppNotFoundError):
        await setup.run_app.execute(PHONE, ZALO.package)
    assert setup.opened == []


@pytest.mark.anyio
async def test_a_new_list_replaces_the_old_one():
    setup = Setup({PHONE: [CHROME, ZALO]})
    await setup.list_apps.execute(PHONE)
    setup.lister.apps[PHONE] = [CHROME]
    await setup.list_apps.execute(PHONE)
    with pytest.raises(AppNotFoundError):
        await setup.run_app.execute(PHONE, ZALO.package)


@pytest.mark.anyio
async def test_a_failed_listing_keeps_the_last_one():
    setup = Setup({PHONE: [CHROME]})
    await setup.list_apps.execute(PHONE)
    del setup.lister.apps[PHONE]
    with pytest.raises(ToolExecutionError):
        await setup.list_apps.execute(PHONE)
    await setup.run_app.execute(PHONE, CHROME.package)
    assert setup.opened == [(PHONE, CHROME.package)]


@pytest.mark.anyio
async def test_opens_nothing_when_listing_fails():
    setup = Setup({})
    with pytest.raises(ToolExecutionError):
        await setup.run_app.execute(PHONE, CHROME.package)
    assert setup.opened == []


# The Default template


@pytest.mark.anyio
async def test_opens_with_exactly_the_default_template():
    setup = Setup({PHONE: [CHROME]})
    await setup.run_app.execute(PHONE, CHROME.package)
    [options] = setup.launcher.launched
    # So no --no-audio, --no-control, --no-vd-system-decorations, --no-vd-destroy-content
    # and no window flag.
    assert sorted(build_scrcpy_args(options)) == [
        "--display-ime-policy=fallback",
        "--new-display",
        f"--serial={PHONE}",
        f"--start-app={CHROME.package}",
    ]


def test_the_default_template_names_no_app():
    options = DEFAULT_TEMPLATE.to_scrcpy_options(PHONE)
    assert options.start_app is None
    assert options.new_display is True
