from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.routers.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.tools.adb import DeviceState, list_devices
from descpy_api.tools.resolver import resolve_tool

# Serials and device names are private, so web pages must not read them.
router = APIRouter(tags=["devices"], dependencies=[Depends(reject_web_pages)])


class DeviceResponse(BaseModel):
    """An attached device. Only a `ready` one can be mirrored."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    serial: str
    state: DeviceState


class DevicesResponse(BaseModel):
    devices: list[DeviceResponse]


@router.get(
    "/devices",
    responses={
        **WEB_PAGE_RESPONSES,
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "adb failed to list the devices",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "adb is unavailable",
        },
    },
)
async def get_devices(settings: Annotated[Settings, Depends(get_settings)]) -> DevicesResponse:
    """List the attached Android devices, including those that can't be mirrored yet."""
    devices = await list_devices(resolve_tool("adb", settings))
    return DevicesResponse(devices=[DeviceResponse.model_validate(device) for device in devices])
