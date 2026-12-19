from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from descpy_api.domain.errors import ToolError, ToolExecutionError, ToolUnavailableError


class ToolErrorResponse(BaseModel):
    detail: str


_STATUS_BY_ERROR: dict[type[ToolError], int] = {
    ToolUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    ToolExecutionError: status.HTTP_502_BAD_GATEWAY,
}


async def _tool_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    status_code = next(
        code for error_type, code in _STATUS_BY_ERROR.items() if isinstance(exc, error_type)
    )
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


def add_tool_error_handlers(app: FastAPI) -> None:
    """Map tool errors to HTTP responses; `detail` never echoes raw tool output."""
    for error_type in _STATUS_BY_ERROR:
        app.add_exception_handler(error_type, _tool_error_handler)
