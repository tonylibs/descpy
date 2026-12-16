"""Temporary proof-of-concept endpoint, to be replaced by a real sessions API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import launch_scrcpy

MIRROR_ARGS = ("--window-title=descpy-poc", "--max-size=1024")

router = APIRouter(prefix="/poc", tags=["poc"])


@router.post(
    "/mirror",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy is unavailable",
        },
    },
)
async def open_mirror(settings: Annotated[Settings, Depends(get_settings)]) -> Response:
    """Launch scrcpy; 202 means it was started, not that a device was mirrored."""
    await launch_scrcpy(resolve_tool("scrcpy", settings), MIRROR_ARGS)
    return Response(status_code=status.HTTP_202_ACCEPTED)
