from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from descpy_api.api.deps import provide_get_app_icons, provide_list_apps, provide_run_app
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.apps import (
    AppIconsRequest,
    AppIconsResponse,
    AppRunRequest,
    DeviceAppsResponse,
)
from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.apps.get_app_icons import GetAppIcons
from descpy_api.application.apps.list_apps import ListApps
from descpy_api.application.apps.run_app import RunApp

# Which apps somebody has is private, and web pages must not open any.
router = APIRouter(
    tags=["apps"],
    dependencies=[Depends(reject_web_pages)],
    responses={
        **WEB_PAGE_RESPONSES,
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "The device didn't list its apps, for example because it isn't attached",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy or adb is unavailable, or a saved template can't be read",
        },
    },
)


@router.get("/devices/{serial}/apps")
async def get_device_apps(
    serial: DeviceSerial,
    list_apps: Annotated[ListApps, Depends(provide_list_apps)],
) -> DeviceAppsResponse:
    """List the apps of a device that can be opened, by name. This can take up to 30 seconds."""
    return DeviceAppsResponse.of(await list_apps.execute(serial))


@router.post("/devices/{serial}/apps/icons")
async def get_device_app_icons(
    serial: DeviceSerial,
    body: AppIconsRequest,
    request: Request,
    response: Response,
    get_icons: Annotated[GetAppIcons, Depends(provide_get_app_icons)],
) -> AppIconsResponse:
    """Read available icons for up to twelve already listed apps of this device."""
    # Plain web forms and resource tags cannot set this header. The route's Origin/Host
    # check also covers cross-origin fetches and DNS rebinding. It is not local app auth.
    if request.headers.get("x-descpy-app-icons") != "1":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "an explicit local icon request is required")
    response.headers["Cache-Control"] = "no-store"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return AppIconsResponse(icons=await get_icons.execute(serial, body.packages))


@router.post(
    "/apps/run",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ToolErrorResponse,
            "description": "The device doesn't have the app, or there is no such template",
        }
    },
)
async def run_app(
    request: AppRunRequest,
    run: Annotated[RunApp, Depends(provide_run_app)],
) -> Response:
    """Open an app in a window of its own; 202 means started, not running.

    The apps of the device are listed first if the app wasn't in the last list.
    """
    await run.execute(request.serial, request.package, request.template_id)
    return Response(status_code=status.HTTP_202_ACCEPTED)
