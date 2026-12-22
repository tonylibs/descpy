from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.domain.devices.entities import Device, DeviceState
from descpy_api.domain.scrcpy.entities import Display

# The serial becomes a process argument, which can't hold a NUL character.
DeviceSerial = Annotated[str, Field(pattern=r"^[^\x00]+$")]


class DeviceResponse(BaseModel):
    """An attached device. Only a `ready` one can be mirrored."""

    name: str
    serial: str
    state: DeviceState
    android_version: str | None = Field(
        description='The Android version for display, such as "14". Null if unknown.'
    )
    api_level: int | None = Field(description="The API level to compare. Null if unknown.")

    @classmethod
    def of(cls, device: Device) -> "DeviceResponse":
        android = device.android
        return cls(
            name=device.name,
            serial=device.serial,
            state=device.state,
            android_version=android.release if android else None,
            api_level=android.api_level if android else None,
        )


class DevicesResponse(BaseModel):
    """The attached devices, by serial."""

    devices: list[DeviceResponse]

    @classmethod
    def of(cls, devices: list[Device]) -> "DevicesResponse":
        return cls(devices=[DeviceResponse.of(device) for device in devices])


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
