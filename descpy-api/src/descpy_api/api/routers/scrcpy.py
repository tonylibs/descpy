from typing import Annotated

from fastapi import APIRouter, Depends, status

from descpy_api.api.deps import provide_get_scrcpy_version
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.scrcpy import ScrcpyVersionResponse
from descpy_api.application.scrcpy.get_version import GetScrcpyVersion

router = APIRouter(prefix="/scrcpy", tags=["scrcpy"])


@router.get(
    "/version",
    responses={
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "scrcpy failed to report its version",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy is unavailable",
        },
    },
)
async def scrcpy_version(
    get_version: Annotated[GetScrcpyVersion, Depends(provide_get_scrcpy_version)],
) -> ScrcpyVersionResponse:
    result = await get_version.execute()
    return ScrcpyVersionResponse(version=result.version, path=str(result.path))
