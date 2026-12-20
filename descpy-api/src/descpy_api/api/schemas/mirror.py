from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.domain.mirror.entities import (
    MAIN_DISPLAY_ID,
    MAX_DISPLAY_ID,
    MirrorQuality,
    MirrorSettings,
    PhoneScreen,
)
from descpy_api.domain.scrcpy.entities import WindowMode

DisplayId = Annotated[int, Field(ge=0, le=MAX_DISPLAY_ID, strict=True)]
StrictBool = Annotated[bool, Field(strict=True)]


class MirrorSettingsResponse(BaseModel):
    """The last-used Mirror settings, or defaults on first use."""

    model_config = ConfigDict(from_attributes=True)

    display_id: int
    quality: MirrorQuality
    audio: bool
    phone_screen: PhoneScreen
    window_mode: WindowMode

    @classmethod
    def of(cls, settings: MirrorSettings) -> "MirrorSettingsResponse":
        return cls.model_validate(settings)


class MirrorRunRequest(BaseModel):
    """Parameters for launching Mirror on one device. Omitted settings use defaults."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    display_id: DisplayId = MAIN_DISPLAY_ID
    quality: MirrorQuality = MirrorQuality.BALANCED
    audio: StrictBool = True
    phone_screen: PhoneScreen = PhoneScreen.ON
    window_mode: WindowMode = WindowMode.NORMAL

    def to_settings(self) -> MirrorSettings:
        return MirrorSettings(
            display_id=self.display_id,
            quality=self.quality,
            audio=self.audio,
            phone_screen=self.phone_screen,
            window_mode=self.window_mode,
        )
