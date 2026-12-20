"""Physical and virtual display config, builders, and option decorators."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from descpy_api.domain.scrcpy.options import DisplayImePolicy, NonNegI32
from descpy_api.domain.scrcpy.profiler._base import OptionsDecorator, PositiveI32, _GroupBuilder

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler


class _UnsetType:
    pass


_UNSET = _UnsetType()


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


class DisplayOptionsDecorator(OptionsDecorator):
    """Applies `profiler.display` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        display = profiler.display
        if display is None:
            return
        options["display_id"] = display.id


class VirtualDisplayConfig(BaseModel):
    """Virtual display creation settings (`--new-display` and related policies)."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    width: PositiveI32 | None = None
    height: PositiveI32 | None = None
    dpi: PositiveI32 | None = None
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

    def default(self) -> Self:
        self._update(width=None, height=None, dpi=None)
        return self

    def resolution(
        self,
        width: int | None,
        height: int | None,
        *,
        dpi: int | None | _UnsetType = _UNSET,
    ) -> Self:
        changes: dict[str, object] = {"width": width, "height": height}
        if not isinstance(dpi, _UnsetType):
            changes["dpi"] = dpi
        self._update(**changes)
        return self

    def dpi(self, value: int | None) -> Self:
        self._update(dpi=value)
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


class VirtualDisplayOptionsDecorator(OptionsDecorator):
    """Applies `profiler.virtual_display` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        vd = profiler.virtual_display
        if vd is None:
            return
        if vd.width is not None and vd.height is not None and vd.dpi is not None:
            options["new_display"] = f"{vd.width}x{vd.height}/{vd.dpi}"
        elif vd.width is not None and vd.height is not None:
            options["new_display"] = f"{vd.width}x{vd.height}"
        elif vd.dpi is not None:
            options["new_display"] = f"/{vd.dpi}"
        else:
            options["new_display"] = True

        if not vd.destroy_content_on_close:
            options["no_vd_destroy_content"] = True
        if not vd.system_decorations:
            options["no_vd_system_decorations"] = True
        if vd.ime_policy is not None:
            options["display_ime_policy"] = vd.ime_policy
