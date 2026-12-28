"""Device policy config, builder, and option decorator."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import ScreenOffTimeoutS
from descpy_api.domain.scrcpy.profiler._base import GroupOptionsDecorator, _GroupBuilder


class DeviceConfig(BaseModel):
    """Device power, screen, and touch behavior during a scrcpy session."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    stay_awake: bool = False
    keep_active: bool = False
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

    def keep_active(self, value: bool = True) -> Self:
        """Keep the screen on as if somebody used the phone, also when it isn't plugged in."""
        self._update(keep_active=value)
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


class DeviceOptionsDecorator(GroupOptionsDecorator[DeviceConfig]):
    group = "device"

    def _apply_group(self, config: DeviceConfig, options: dict[str, Any]) -> None:
        if config.stay_awake:
            options["stay_awake"] = True
        if config.keep_active:
            options["keep_active"] = True
        if config.turn_screen_off:
            options["turn_screen_off"] = True
        if config.power_off_on_close:
            options["power_off_on_close"] = True
        if config.show_touches:
            options["show_touches"] = True
        if config.screen_off_timeout_s is not None:
            options["screen_off_timeout"] = config.screen_off_timeout_s
