"""Physical and virtual display config, builders, and option decorators."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from descpy_api.domain.scrcpy.options import DisplayImePolicy, NonNegI32, PositiveI32
from descpy_api.domain.scrcpy.profiler._base import GroupOptionsDecorator, _GroupBuilder


class DisplayConfig(BaseModel):
    """Physical display targeting on the connected Android device."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    id: NonNegI32 = 0


class DisplayBuilder(_GroupBuilder[DisplayConfig]):
    def __init__(self, initial: DisplayConfig | None = None) -> None:
        super().__init__(DisplayConfig, initial)

    def id(self, value: int) -> Self:
        self._update(id=value)
        return self


class DisplayOptionsDecorator(GroupOptionsDecorator[DisplayConfig]):
    group = "display"

    def _apply_group(self, config: DisplayConfig, options: dict[str, Any]) -> None:
        options["display_id"] = config.id


class VirtualDisplayConfig(BaseModel):
    """Virtual display creation settings (`--new-display` and related policies)."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    width: PositiveI32 | None = None
    height: PositiveI32 | None = None
    dpi: PositiveI32 | None = None
    flex: bool = False
    destroy_content_on_close: bool = True
    system_decorations: bool = True
    ime_policy: DisplayImePolicy | None = None

    @model_validator(mode="after")
    def _check_paired_dimensions(self) -> Self:
        if (self.width is None) != (self.height is None):
            raise ValueError("width and height must be set together")
        return self


class VirtualDisplayBuilder(_GroupBuilder[VirtualDisplayConfig]):
    def __init__(self, initial: VirtualDisplayConfig | None = None) -> None:
        super().__init__(VirtualDisplayConfig, initial)

    def default_size(self) -> Self:
        """Use the size and DPI that scrcpy picks. The other settings stay as they are."""
        self._update(width=None, height=None, dpi=None)
        return self

    def resolution(self, width: int | None, height: int | None) -> Self:
        self._update(width=width, height=height)
        return self

    def dpi(self, value: int | None) -> Self:
        self._update(dpi=value)
        return self

    def flex(self, value: bool = True) -> Self:
        """Let the display follow the size of the window. The resolution is where it starts."""
        self._update(flex=value)
        return self

    def destroy_content_on_close(self, value: bool = True) -> Self:
        self._update(destroy_content_on_close=value)
        return self

    def system_decorations(self, value: bool = True) -> Self:
        self._update(system_decorations=value)
        return self

    def ime_policy(self, value: DisplayImePolicy | None) -> Self:
        self._update(ime_policy=value)
        return self


class VirtualDisplayOptionsDecorator(GroupOptionsDecorator[VirtualDisplayConfig]):
    group = "virtual_display"

    def _apply_group(self, config: VirtualDisplayConfig, options: dict[str, Any]) -> None:
        if config.width is not None and config.height is not None and config.dpi is not None:
            options["new_display"] = f"{config.width}x{config.height}/{config.dpi}"
        elif config.width is not None and config.height is not None:
            options["new_display"] = f"{config.width}x{config.height}"
        elif config.dpi is not None:
            options["new_display"] = f"/{config.dpi}"
        else:
            options["new_display"] = True

        if config.flex:
            options["flex_display"] = True
            # A window that starts smaller than the display, because the PC's screen is, only
            # resizes the display once the user resizes it. Until then, scrcpy would cut off
            # what doesn't fit.
            options["render_fit"] = "letterbox"
        if not config.destroy_content_on_close:
            options["no_vd_destroy_content"] = True
        if not config.system_decorations:
            options["no_vd_system_decorations"] = True
        if config.ime_policy is not None:
            options["display_ime_policy"] = config.ime_policy
