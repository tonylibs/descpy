import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from descpy_api.domain.errors import (
    AppNotFoundError,
    AudioOffError,
    StorageError,
    ToolExecutionError,
    ToolUnavailableError,
    UnsupportedDeviceError,
)

logger = logging.getLogger(__name__)


class ToolErrorResponse(BaseModel):
    detail: str


_STATUS_BY_ERROR: dict[type[Exception], int] = {
    ToolUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    ToolExecutionError: status.HTTP_502_BAD_GATEWAY,
    AppNotFoundError: status.HTTP_404_NOT_FOUND,
    UnsupportedDeviceError: status.HTTP_409_CONFLICT,
    AudioOffError: status.HTTP_409_CONFLICT,
}


async def _domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    status_code = next(
        code for error_type, code in _STATUS_BY_ERROR.items() if isinstance(exc, error_type)
    )
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


async def _storage_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("%s", exc, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": "storage unavailable"}
    )


def add_error_handlers(app: FastAPI) -> None:
    """Map domain errors to HTTP responses; `detail` never has tool output or SQL."""
    for error_type in _STATUS_BY_ERROR:
        app.add_exception_handler(error_type, _domain_error_handler)
    app.add_exception_handler(StorageError, _storage_error_handler)
