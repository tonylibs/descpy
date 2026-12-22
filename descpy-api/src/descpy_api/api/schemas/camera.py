from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.domain.camera.entities import (
    CameraFacing,
    CameraQuality,
    CameraRotation,
    CameraSettings,
)


def _reject_other_types(value: object) -> object:
    # Pydantic would take false for 0.
    if type(value) is not int and not isinstance(value, CameraRotation):
        raise ValueError("expected an integer")
    return value


Rotation = Annotated[CameraRotation, BeforeValidator(_reject_other_types)]
StrictBool = Annotated[bool, Field(strict=True)]


class CameraSettingsResponse(BaseModel):
    """The last-used Camera settings, or defaults on first use."""

    model_config = ConfigDict(from_attributes=True)

    facing: CameraFacing
    quality: CameraQuality
    rotation: CameraRotation
    microphone: bool

    @classmethod
    def of(cls, settings: CameraSettings) -> "CameraSettingsResponse":
        return cls.model_validate(settings)


class CameraRunRequest(BaseModel):
    """Parameters for opening a camera of one device. Omitted settings use defaults."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    facing: CameraFacing = CameraFacing.BACK
    quality: CameraQuality = CameraQuality.FHD
    rotation: Rotation = CameraRotation.NONE
    microphone: StrictBool = False

    def to_settings(self) -> CameraSettings:
        return CameraSettings(
            facing=self.facing,
            quality=self.quality,
            rotation=self.rotation,
            microphone=self.microphone,
        )
