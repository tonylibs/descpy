from typing import Any

from descpy_api.domain.apps.entities import DeviceApp
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler import (
    OptionsCompiler,
    OptionsDecorator,
    Profiler,
    build_options_compiler,
)

# More than a title bar shows. Windows can't start a command longer than 32,767 characters.
MAX_TITLE_LENGTH = 200


class StartAppDecorator(OptionsDecorator):
    """Adds the app to open, which a Profiler doesn't name."""

    def __init__(self, delegate: OptionsCompiler, package: str) -> None:
        super().__init__(delegate)
        self._package = package

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        options["start_app"] = self._package


def app_options(template: Profiler, serial: str, app: DeviceApp) -> ScrcpyOptions:
    """Return the options that open an app on a device with the given template."""
    title = _window_title(app)
    profiler = template.to_builder().window(lambda w: w.title(title)).build()
    compiler = StartAppDecorator(build_options_compiler(), app.package)
    return profiler.to_scrcpy_options(serial, compiler=compiler)


def _window_title(app: DeviceApp) -> str:
    """Return the app's name, without what would keep scrcpy from starting.

    Whoever made the app chose its name, so it can hold anything.
    """
    return app.name.replace("\x00", "")[:MAX_TITLE_LENGTH] or app.package
