from typing import Any

from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.domain.scrcpy.profiler import (
    OptionsCompiler,
    OptionsDecorator,
    Profiler,
    build_options_compiler,
)


class StartAppDecorator(OptionsDecorator):
    """Adds the app to open, which a Profiler doesn't name."""

    def __init__(self, delegate: OptionsCompiler, package: str) -> None:
        super().__init__(delegate)
        self._package = package

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        options["start_app"] = self._package


def app_options(template: Profiler, serial: str, package: str) -> ScrcpyOptions:
    """Return the options that open an app on a device with the given template."""
    compiler = StartAppDecorator(build_options_compiler(), package)
    return template.to_scrcpy_options(serial, compiler=compiler)
