from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from descpy_api.api.deps import provide_get_dex_settings, provide_run_dex
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.dex import DexRunRequest, DexSettingsResponse
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.dex.get_settings import GetDexSettings
from descpy_api.application.dex.run_dex import RunDex

router = APIRouter(
    prefix="/dex",
    tags=["dex"],
    dependencies=[Depends(reject_web_pages)],
    responses=WEB_PAGE_RESPONSES,
)


@router.get(
    "/settings",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "The saved Dex settings can't be read",
        }
    },
)
async def get_dex_settings(
    get_settings: Annotated[GetDexSettings, Depends(provide_get_dex_settings)],
) -> DexSettingsResponse:
    """Return the last-used Dex settings, or defaults on first use."""
    return DexSettingsResponse.of(await get_settings.execute())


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
async def run_dex(
    request: DexRunRequest,
    run: Annotated[RunDex, Depends(provide_run_dex)],
) -> Response:
    """Run Dex on a device; 202 means started, not running.

    The resolved settings are saved and returned by `GET /dex/settings` from then on.
    """
    await run.execute(request.serial, request.to_settings())
    return Response(status_code=status.HTTP_202_ACCEPTED)
