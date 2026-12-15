from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import get_scrcpy_version

router = APIRouter(prefix="/scrcpy", tags=["scrcpy"])


class ScrcpyVersionResponse(BaseModel):
    version: str
    path: str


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
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScrcpyVersionResponse:
    result = await get_scrcpy_version(resolve_tool("scrcpy", settings))
    return ScrcpyVersionResponse(version=result.version, path=str(result.path))
