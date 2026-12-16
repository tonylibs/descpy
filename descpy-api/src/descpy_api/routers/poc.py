"""Temporary proof-of-concept endpoint, to be replaced by a real sessions API."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from descpy_api.config import Settings, get_settings
from descpy_api.routers.errors import ToolErrorResponse
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import launch_scrcpy

MIRROR_ARGS = ("--window-title=descpy-poc", "--max-size=1024")

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})


def reject_web_pages(request: Request) -> None:
    """Stop web pages from calling this API through the user's browser.

    Browsers send `Origin` with every cross-site POST, and the Host check covers DNS
    rebinding. Local programs are not stopped: that needs the per-launch token (ADR-0001).
    """
    origin = request.headers.get("origin")
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    is_local_host = request.url.hostname in _LOCAL_HOSTS
    if not is_local_host or (origin is not None and origin != own_origin):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "cross-site requests are not allowed")


router = APIRouter(prefix="/poc", tags=["poc"], dependencies=[Depends(reject_web_pages)])


@router.post(
    "/mirror",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_403_FORBIDDEN: {
            "model": ToolErrorResponse,
            "description": "The request came from a web page or used a non-local host name",
        },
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
