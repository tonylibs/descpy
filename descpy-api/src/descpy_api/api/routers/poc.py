"""Temporary proof-of-concept endpoint, to be replaced by a real sessions API."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from descpy_api.api.deps import get_process_runner
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.poc import MirrorRequest
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import launch_scrcpy
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

router = APIRouter(prefix="/poc", tags=["poc"], dependencies=[Depends(reject_web_pages)])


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
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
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
        runner,
        runner.resolve("scrcpy"),
        build_scrcpy_args(options),
        adb=runner.resolve("adb"),
    )
    return Response(status_code=status.HTTP_202_ACCEPTED)
