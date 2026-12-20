from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.domain.devices.entities import Device, DeviceState
from descpy_api.domain.scrcpy.entities import Display

# The serial becomes a process argument, which can't hold a NUL character.
DeviceSerial = Annotated[str, Field(pattern=r"^[^\x00]+$")]


class DeviceResponse(BaseModel):
    """An attached device. Only a `ready` one can be mirrored."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    serial: str
    state: DeviceState


class DevicesResponse(BaseModel):
    """The attached devices, by serial."""

    devices: list[DeviceResponse]

    @classmethod
    def of(cls, devices: list[Device]) -> "DevicesResponse":
        return cls(devices=[DeviceResponse.model_validate(device) for device in devices])


class DisplayResponse(BaseModel):
    """An active display of a device."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    size: str | None


class DeviceDisplaysResponse(BaseModel):
    """The active displays of a device, with the main screen first."""

    displays: list[DisplayResponse]

    @classmethod
    def of(cls, displays: list[Display]) -> "DeviceDisplaysResponse":
        return cls(displays=[DisplayResponse.model_validate(display) for display in displays])
