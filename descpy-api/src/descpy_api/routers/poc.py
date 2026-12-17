"""Temporary proof-of-concept endpoint, to be replaced by a real sessions API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.routers.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import launch_scrcpy
from descpy_api.tools.scrcpy_command import build_scrcpy_args
from descpy_api.tools.scrcpy_options import ScrcpyOptions

router = APIRouter(prefix="/poc", tags=["poc"], dependencies=[Depends(reject_web_pages)])


class MirrorRequest(BaseModel):
    """The device to mirror, by its serial from `GET /devices`."""

    model_config = ConfigDict(extra="forbid")

    serial: Annotated[str, Field(pattern=r"^[^\x00]+$")]


@router.post(
    "/mirror",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        **WEB_PAGE_RESPONSES,
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy or adb is unavailable",
        },
    },
)
async def open_mirror(
    settings: Annotated[Settings, Depends(get_settings)],
    mirror: MirrorRequest | None = None,
) -> Response:
    """Launch scrcpy; 202 means it was started, not that a device was mirrored.

    Without a body, scrcpy picks the device, which fails when several are attached.
    """
    options = ScrcpyOptions(
        window_title="descpy-poc",
        max_size=1024,
        serial=mirror.serial if mirror else None,
    )
    await launch_scrcpy(
        resolve_tool("scrcpy", settings),
        build_scrcpy_args(options),
        adb=resolve_tool("adb", settings),
    )
    return Response(status_code=status.HTTP_202_ACCEPTED)
