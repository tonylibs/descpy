from collections.abc import AsyncIterable, AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.sse import EventSourceResponse
from pydantic import BaseModel, ConfigDict

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.routers.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.shutdown import end_on_shutdown
from descpy_api.tools.adb import Device, DeviceState, list_devices
from descpy_api.tools.adb_tracker import DeviceFeed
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
    """The attached devices, by serial."""

    devices: list[DeviceResponse]

    @classmethod
    def of(cls, devices: list[Device]) -> "DevicesResponse":
        return cls(devices=[DeviceResponse.model_validate(device) for device in devices])


_ADB_ERROR_RESPONSES = {
    status.HTTP_502_BAD_GATEWAY: {
        "model": ToolErrorResponse,
        "description": "adb failed to list the devices",
    },
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ToolErrorResponse,
        "description": "adb is unavailable",
    },
}


@router.get("/devices", responses={**WEB_PAGE_RESPONSES, **_ADB_ERROR_RESPONSES})
async def get_devices(settings: Annotated[Settings, Depends(get_settings)]) -> DevicesResponse:
    """List the attached Android devices, including those that can't be mirrored yet."""
    return DevicesResponse.of(await list_devices(resolve_tool("adb", settings)))


async def open_device_feed(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[DeviceFeed]:
    """Start following devices before the stream starts, so that failures get a status.

    The feed, and with it adb, ends when the client leaves.
    """
    feed = await DeviceFeed.open(resolve_tool("adb", settings))
    try:
        yield feed
    finally:
        feed.close()


@router.get(
    "/devices/events",
    response_class=EventSourceResponse,
    responses={**WEB_PAGE_RESPONSES, **_ADB_ERROR_RESPONSES},
)
async def stream_devices(
    feed: Annotated[DeviceFeed, Depends(open_device_feed)],
) -> AsyncIterable[DevicesResponse]:
    """Send the attached devices now and again after every change, as server-sent events.

    Each event holds the whole list, as `GET /devices` returns it. A comment is sent
    when nothing changed for 15 seconds. The stream ends when adb stops reporting
    changes or the sidecar stops; reconnect to start again.
    """
    with end_on_shutdown(feed.close):
        while (devices := await feed.next()) is not None:
            yield DevicesResponse.of(devices)
