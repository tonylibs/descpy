from pydantic import BaseModel, ConfigDict

from descpy_api.domain.devices.entities import Device, DeviceState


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
