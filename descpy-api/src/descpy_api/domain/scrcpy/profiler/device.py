"""Device policy config, builder, and option decorator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import ScreenOffTimeoutS
from descpy_api.domain.scrcpy.profiler._base import OptionsDecorator, _GroupBuilder

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler


class DeviceConfig(BaseModel):
    """Device power, screen, and touch behavior during a scrcpy session."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    stay_awake: bool = False
    turn_screen_off: bool = False
    power_off_on_close: bool = False
    show_touches: bool = False
    screen_off_timeout_s: ScreenOffTimeoutS | None = None


class DeviceBuilder(_GroupBuilder[DeviceConfig]):
    def __init__(self, initial: DeviceConfig | None = None) -> None:
        super().__init__(DeviceConfig, initial)

    def stay_awake(self, value: bool = True) -> Self:
        self._update(stay_awake=value)
        return self

    def turn_screen_off(self, value: bool = True) -> Self:
        self._update(turn_screen_off=value)
        return self

    def power_off_on_close(self, value: bool = True) -> Self:
        self._update(power_off_on_close=value)
        return self

    def show_touches(self, value: bool = True) -> Self:
        self._update(show_touches=value)
        return self

    def screen_off_timeout_s(self, value: int | None) -> Self:
        self._update(screen_off_timeout_s=value)
        return self


class DeviceOptionsDecorator(OptionsDecorator):
    """Applies `profiler.device` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        device = profiler.device
        if device is None:
            return
        if device.stay_awake:
            options["stay_awake"] = True
        if device.turn_screen_off:
            options["turn_screen_off"] = True
        if device.power_off_on_close:
            options["power_off_on_close"] = True
        if device.show_touches:
            options["show_touches"] = True
        if device.screen_off_timeout_s is not None:
            options["screen_off_timeout"] = device.screen_off_timeout_s
