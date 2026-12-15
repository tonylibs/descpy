from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from descpy_api.config import Settings, get_settings
from descpy_api.tools.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import get_scrcpy_version

router = APIRouter(prefix="/scrcpy", tags=["scrcpy"])


class ScrcpyVersionResponse(BaseModel):
    version: str
    path: str


class ToolErrorResponse(BaseModel):
    detail: str


@router.get(
    "/version",
    response_model=ScrcpyVersionResponse,
    responses={
        502: {"model": ToolErrorResponse, "description": "scrcpy failed to report its version"},
        503: {"model": ToolErrorResponse, "description": "scrcpy is unavailable"},
    },
)
async def scrcpy_version(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScrcpyVersionResponse:
    try:
        result = await get_scrcpy_version(resolve_tool("scrcpy", settings))
    except ToolUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ToolExecutionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return ScrcpyVersionResponse(version=result.version, path=str(result.path))
