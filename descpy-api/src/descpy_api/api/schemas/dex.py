from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.domain.dex.entities import DexOnClose, DexResolution, DexSettings
from descpy_api.domain.scrcpy.entities import WindowMode

StrictBool = Annotated[bool, Field(strict=True)]


class DexSettingsResponse(BaseModel):
    """The last-used Dex settings, or defaults on first use."""

    model_config = ConfigDict(from_attributes=True)

    resolution: DexResolution
    on_close: DexOnClose
    audio: bool
    window_mode: WindowMode

    @classmethod
    def of(cls, settings: DexSettings) -> "DexSettingsResponse":
        return cls.model_validate(settings)


class DexRunRequest(BaseModel):
    """Parameters for launching Dex on one device. Omitted settings use defaults."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    resolution: DexResolution = DexResolution.FHD
    on_close: DexOnClose = DexOnClose.MOVE
    audio: StrictBool = True
    window_mode: WindowMode = WindowMode.NORMAL

    def to_settings(self) -> DexSettings:
        return DexSettings(
            resolution=self.resolution,
            on_close=self.on_close,
            audio=self.audio,
            window_mode=self.window_mode,
        )
