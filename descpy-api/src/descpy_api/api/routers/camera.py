from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from descpy_api.api.deps import provide_get_camera_settings, provide_run_camera
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.camera import CameraRunRequest, CameraSettingsResponse
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.camera.get_settings import GetCameraSettings
from descpy_api.application.camera.run_camera import RunCamera

router = APIRouter(
    prefix="/camera",
    tags=["camera"],
    dependencies=[Depends(reject_web_pages)],
    responses=WEB_PAGE_RESPONSES,
)


@router.get(
    "/settings",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "The saved Camera settings can't be read",
        }
    },
)
async def get_camera_settings(
    get_settings: Annotated[GetCameraSettings, Depends(provide_get_camera_settings)],
) -> CameraSettingsResponse:
    """Return the last-used Camera settings, or defaults on first use."""
    return CameraSettingsResponse.of(await get_settings.execute())


@router.post(
    "/run",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ToolErrorResponse,
            "description": "The device has an Android version older than 12",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "The device didn't answer, or the camera couldn't be opened",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy or adb is unavailable",
        },
    },
)
async def run_camera(
    request: CameraRunRequest,
    run: Annotated[RunCamera, Depends(provide_run_camera)],
) -> Response:
    """Open a camera of a device and watch it for 10 seconds.

    202 means that no failure was seen in that time, not that the picture is visible. The
    resolved settings are saved and returned by `GET /camera/settings` from then on.
    """
    await run.execute(request.serial, request.to_settings())
    return Response(status_code=status.HTTP_202_ACCEPTED)
