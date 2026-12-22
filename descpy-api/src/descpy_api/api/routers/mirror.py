from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from descpy_api.api.deps import provide_get_mirror_settings, provide_run_mirror
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.mirror import MirrorRunRequest, MirrorSettingsResponse
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.mirror.get_settings import GetMirrorSettings
from descpy_api.application.mirror.run_mirror import RunMirror

router = APIRouter(
    prefix="/mirror",
    tags=["mirror"],
    dependencies=[Depends(reject_web_pages)],
    responses=WEB_PAGE_RESPONSES,
)


@router.get(
    "/settings",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "The saved Mirror settings can't be read",
        }
    },
)
async def get_mirror_settings(
    get_settings: Annotated[GetMirrorSettings, Depends(provide_get_mirror_settings)],
) -> MirrorSettingsResponse:
    """Return the last-used Mirror settings, or defaults on first use."""
    return MirrorSettingsResponse.of(await get_settings.execute())


@router.post(
    "/run",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy or adb is unavailable",
        }
    },
)
async def run_mirror(
    request: MirrorRunRequest,
    run: Annotated[RunMirror, Depends(provide_run_mirror)],
) -> Response:
    """Run Mirror on a device; 202 means started, not mirrored.

    The resolved settings are saved and returned by `GET /mirror/settings` from then on.
    """
    await run.execute(request.serial, request.to_settings())
    return Response(status_code=status.HTTP_202_ACCEPTED)
