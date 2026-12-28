import json
import logging

from fastapi import FastAPI, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from descpy_api.domain.errors import (
    AppNotFoundError,
    AudioOffError,
    StorageError,
    TemplateNameTakenError,
    TemplateNotFoundError,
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
    TemplateNotFoundError: status.HTTP_404_NOT_FOUND,
    UnsupportedDeviceError: status.HTTP_409_CONFLICT,
    AudioOffError: status.HTTP_409_CONFLICT,
    TemplateNameTakenError: status.HTTP_409_CONFLICT,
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


async def _validation_error_handler(_request: Request, exc: RequestValidationError) -> Response:
    """Answer as FastAPI does, but escape the input that it repeats.

    JSON can hold half a character, such as "\\ud800", which UTF-8 can't encode. FastAPI's own
    handler fails on it with a 500.
    """
    return Response(
        json.dumps({"detail": jsonable_encoder(exc.errors())}),
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        media_type="application/json",
    )


def add_error_handlers(app: FastAPI) -> None:
    """Map domain errors to HTTP responses; `detail` never has tool output or SQL."""
    for error_type in _STATUS_BY_ERROR:
        app.add_exception_handler(error_type, _domain_error_handler)
    app.add_exception_handler(StorageError, _storage_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
