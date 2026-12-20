"""Window config, builder, and option decorator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ConfigDict, field_validator

from descpy_api.domain.scrcpy.entities import WindowMode
from descpy_api.domain.scrcpy.options import U16, WindowPosition, reject_nul
from descpy_api.domain.scrcpy.profiler._base import OptionsDecorator, _GroupBuilder

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler


class WindowConfig(BaseModel):
    """Desktop window mode, title, geometry, and display policies."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    mode: WindowMode = WindowMode.NORMAL
    title: str | None = None
    width: U16 | None = None
    height: U16 | None = None
    x: WindowPosition | None = None
    y: WindowPosition | None = None
    borderless: bool = False
    disable_screensaver: bool = False

    @field_validator("title")
    @classmethod
    def _validate_title(cls, value: str | None) -> str | None:
        if value is not None:
            reject_nul(value, "window title")
        return value


class WindowBuilder(_GroupBuilder[WindowConfig]):
    def __init__(self, initial: WindowConfig | None = None) -> None:
        super().__init__(WindowConfig, initial)

    def mode(self, value: WindowMode) -> Self:
        self._update(mode=value)
        return self

    def title(self, value: str | None) -> Self:
        self._update(title=value)
        return self

    def size(self, width: int | None, height: int | None) -> Self:
        self._update(width=width, height=height)
        return self

    def position(self, x: WindowPosition | None, y: WindowPosition | None) -> Self:
        self._update(x=x, y=y)
        return self

    def borderless(self, value: bool = True) -> Self:
        self._update(borderless=value)
        return self

    def disable_screensaver(self, value: bool = True) -> Self:
        self._update(disable_screensaver=value)
        return self


class WindowOptionsDecorator(OptionsDecorator):
    """Applies `profiler.window` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        window = profiler.window
        if window is None:
            return
        if window.mode is WindowMode.ALWAYS_ON_TOP:
            options["always_on_top"] = True
        elif window.mode is WindowMode.FULLSCREEN:
            options["fullscreen"] = True
        if window.title is not None:
            options["window_title"] = window.title
        if window.width is not None:
            options["window_width"] = window.width
        if window.height is not None:
            options["window_height"] = window.height
        if window.x is not None:
            options["window_x"] = window.x
        if window.y is not None:
            options["window_y"] = window.y
        if window.borderless:
            options["window_borderless"] = True
        if window.disable_screensaver:
            options["disable_screensaver"] = True
