"""Use-case unit tests for listing and opening apps, using in-memory fakes."""

import pytest

from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.apps.run_app import RunApp
from descpy_api.domain.apps.entities import AppKind, DeviceApp
from descpy_api.domain.apps.options import MAX_TITLE_LENGTH
from descpy_api.domain.errors import (
    AppNotFoundError,
    StorageError,
    TemplateNotFoundError,
    ToolExecutionError,
)
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE,
    AppTemplate,
    OnOpen,
    StartingSize,
    TemplateSettings,
)
from descpy_api.infrastructure.apps.known_apps import InMemoryKnownApps
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

PHONE = "1A2B3C4D"
TABLET = "5E6F7A8B"
CHROME = DeviceApp("Chrome", "com.android.chrome", AppKind.SYSTEM)
ZALO = DeviceApp("Zalo", "com.zing.zalo", AppKind.USER)
BIG = AppTemplate(
    3, "Big browser", TemplateSettings(starting_size=StartingSize.FHD, on_open=OnOpen.RESTART)
)
# What the Default template adds to the serial, the package and the title.
DEFAULT_ARGS = [
    "--display-ime-policy=fallback",
    "--flex-display",
    "--keep-active",
    "--new-display=412x915/160",
    "--no-vd-system-decorations",
    "--render-fit=letterbox",
    "--video-bit-rate=16M",
]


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


class FakeTemplates:
    """Has one user template, or a database that can't be used."""

    def __init__(self) -> None:
        self.is_broken = False

    async def get(self, template_id: int) -> AppTemplate:
        if self.is_broken:
            raise StorageError("storage could not be used")
        if template_id != BIG.id:
            raise TemplateNotFoundError("there is no such template")
        return BIG


class Setup:
    def __init__(self, apps: dict[str, list[DeviceApp]]) -> None:
        self.templates = FakeTemplates()
        self.lister = FakeAppLister(apps)
        self.launcher = FakeLauncher()
        known = InMemoryKnownApps()
        self.list_apps = ListApps(self.lister, known)
        self.run_app = RunApp(self.list_apps, known, self.templates, self.launcher)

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
    # So no --no-audio, --no-control, --no-vd-destroy-content and no window flag but the title.
    assert sorted(build_scrcpy_args(options)) == [
        *DEFAULT_ARGS[:-1],
        f"--serial={PHONE}",
        f"--start-app={CHROME.package}",
        DEFAULT_ARGS[-1],
        "--window-title=Chrome",
    ]


def test_the_default_template_names_no_app():
    options = DEFAULT_TEMPLATE.settings.to_profiler().to_scrcpy_options(PHONE)
    assert options.start_app is None
    assert options.window_title is None


# User templates


@pytest.mark.anyio
async def test_opens_with_a_user_template():
    setup = Setup({PHONE: [CHROME]})
    await setup.run_app.execute(PHONE, CHROME.package, BIG.id)
    [options] = setup.launcher.launched
    assert options.new_display == "1920x1080/160"
    assert options.start_app == f"+{CHROME.package}"
    assert options.window_title == "Chrome"


@pytest.mark.anyio
async def test_an_unknown_template_opens_and_lists_nothing():
    setup = Setup({PHONE: [CHROME]})
    with pytest.raises(TemplateNotFoundError):
        await setup.run_app.execute(PHONE, CHROME.package, 4)
    assert setup.opened == []
    assert setup.lister.requested == []


@pytest.mark.anyio
async def test_default_needs_no_database():
    setup = Setup({PHONE: [CHROME]})
    setup.templates.is_broken = True
    await setup.run_app.execute(PHONE, CHROME.package)
    await setup.run_app.execute(PHONE, CHROME.package, DEFAULT_TEMPLATE.id)
    assert setup.opened == [(PHONE, CHROME.package)] * 2
    with pytest.raises(StorageError):
        await setup.run_app.execute(PHONE, CHROME.package, BIG.id)


@pytest.mark.anyio
async def test_a_template_opens_only_apps_that_the_device_has():
    setup = Setup({PHONE: [CHROME]})
    with pytest.raises(AppNotFoundError):
        await setup.run_app.execute(PHONE, ZALO.package, BIG.id)
    assert setup.opened == []


# The window title


async def title_args(app: DeviceApp) -> list[str]:
    """Open the app, and return the arguments that don't come from its package or template."""
    setup = Setup({PHONE: [app]})
    await setup.run_app.execute(PHONE, app.package)
    [options] = setup.launcher.launched
    others = {
        *DEFAULT_ARGS,
        f"--serial={PHONE}",
        f"--start-app={app.package}",
    }
    return [arg for arg in build_scrcpy_args(options) if arg not in others]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("🎵 Nhạc của tôi 音楽", id="emoji-and-non-latin"),
        pytest.param("""Bob's "best" app""", id="quotes"),
        pytest.param("--record=x.mp4", id="flag"),
        pytest.param("x --no-control --record=x.mp4", id="flags-after-a-space"),
    ],
)
async def test_an_unusual_name_stays_one_title_argument(name):
    app = DeviceApp(name, "com.example.odd", AppKind.USER)
    assert await title_args(app) == [f"--window-title={name}"]


@pytest.mark.anyio
async def test_the_title_of_a_sleeping_app_is_its_package():
    app = DeviceApp("com.example.music", "com.example.music", AppKind.USER, asleep=True)
    assert await title_args(app) == ["--window-title=com.example.music"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("name", "title"),
    [
        pytest.param("Mu\x00sic", "Music", id="nul"),
        pytest.param("\x00", "com.example.odd", id="only-nul"),
        pytest.param("a" * 40_000, "a" * MAX_TITLE_LENGTH, id="too-long-for-a-command"),
    ],
)
async def test_a_name_that_no_argument_can_carry_still_opens_the_app(name, title):
    app = DeviceApp(name, "com.example.odd", AppKind.USER)
    assert await title_args(app) == [f"--window-title={title}"]


@pytest.mark.anyio
async def test_the_title_follows_the_last_list_of_the_same_device():
    package = "com.example.music"
    asleep = DeviceApp(package, package, AppKind.USER, asleep=True)
    setup = Setup({PHONE: [asleep], TABLET: [DeviceApp("Musik", package, AppKind.USER)]})
    await setup.list_apps.execute(PHONE)
    await setup.list_apps.execute(TABLET)
    await setup.run_app.execute(PHONE, package)
    setup.lister.apps[PHONE] = [DeviceApp("Music", package, AppKind.USER)]
    await setup.list_apps.execute(PHONE)
    await setup.run_app.execute(PHONE, package)
    assert [options.window_title for options in setup.launcher.launched] == [package, "Music"]
