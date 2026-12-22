from collections.abc import AsyncIterable, AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.sse import EventSourceResponse

from descpy_api.api.deps import (
    provide_follow_devices,
    provide_list_devices,
    provide_list_displays,
)
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.devices import (
    DeviceDisplaysResponse,
    DeviceSerial,
    DevicesResponse,
)
from descpy_api.api.shutdown import end_on_shutdown
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.devices.follow_devices import FollowDevices
from descpy_api.application.devices.list_devices import ListDevices
from descpy_api.application.devices.list_displays import ListDisplays
from descpy_api.domain.devices.ports import DeviceChanges

# Serials and device names are private, so web pages must not read them.
router = APIRouter(tags=["devices"], dependencies=[Depends(reject_web_pages)])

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

_DISPLAYS_ERROR_RESPONSES = {
    status.HTTP_502_BAD_GATEWAY: {
        "model": ToolErrorResponse,
        "description": "The device didn't answer, for example because it isn't attached",
    },
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ToolErrorResponse,
        "description": "scrcpy or adb is unavailable",
    },
}


@router.get("/devices", responses={**WEB_PAGE_RESPONSES, **_ADB_ERROR_RESPONSES})
async def get_devices(
    list_devices: Annotated[ListDevices, Depends(provide_list_devices)],
) -> DevicesResponse:
    """List the attached Android devices, including those that can't be mirrored yet."""
    return DevicesResponse.of(await list_devices.execute())


@router.get(
    "/devices/{serial}/displays",
    responses={**WEB_PAGE_RESPONSES, **_DISPLAYS_ERROR_RESPONSES},
)
async def get_device_displays(
    serial: DeviceSerial,
    list_displays: Annotated[ListDisplays, Depends(provide_list_displays)],
) -> DeviceDisplaysResponse:
    """List the active displays of a device, with the main screen first."""
    return DeviceDisplaysResponse.of(await list_displays.execute(serial))


async def open_device_feed(
    follow_devices: Annotated[FollowDevices, Depends(provide_follow_devices)],
) -> AsyncIterator[DeviceChanges]:
    """Start following devices before the stream starts, so that failures get a status.

    The feed, and with it adb, ends when the client leaves.
    """
    feed = await follow_devices.execute()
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
    feed: Annotated[DeviceChanges, Depends(open_device_feed)],
) -> AsyncIterable[DevicesResponse]:
    """Send the attached devices now and again after every change, as server-sent events.

    Each event holds the whole list, as `GET /devices` returns it. A comment is sent
    when nothing changed for 15 seconds. The stream ends when adb stops reporting
    changes or the sidecar stops; reconnect to start again.
    """
    with end_on_shutdown(feed.close):
        while (devices := await feed.next()) is not None:
            yield DevicesResponse.of(devices)
