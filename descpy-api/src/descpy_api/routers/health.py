import asyncio
import logging
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from descpy_api.config import Settings, get_settings
from descpy_api.tools.adb import get_adb_version
from descpy_api.tools.errors import ToolError, ToolExecutionError, ToolUnavailableError
from descpy_api.tools.resolver import resolve_tool
from descpy_api.tools.scrcpy import get_scrcpy_version

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Readiness to mirror; `reason` and `hint` are set only when unhealthy."""

    healthy: bool
    reason: str | None
    hint: str | None


class Problem(NamedTuple):
    reason: str
    hint: str


# Shown to users, so these texts must not name internal tools.
PROBLEM_BY_ERROR: dict[type[ToolError], Problem] = {
    ToolUnavailableError: Problem(
        reason="A required component is missing or damaged.",
        hint="Reinstall descpy, then try again.",
    ),
    ToolExecutionError: Problem(
        reason="A required component isn't working.",
        hint="Try again. If that doesn't help, reinstall descpy.",
    ),
}


@router.get("/health")
async def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Report whether descpy is ready to mirror; an unhealthy result is also a 200."""
    try:
        scrcpy = resolve_tool("scrcpy", settings)
        adb = resolve_tool("adb", settings)
        # In parallel, so that two slow tools don't exceed the app's request timeout.
        await asyncio.gather(get_scrcpy_version(scrcpy), get_adb_version(adb))
    except ToolError as exc:
        logger.warning(
            "health check failed: %s (tools manifest: %s)",
            exc,
            settings.tools_manifest,
            exc_info=True,
        )
        problem = next(
            problem
            for error_type, problem in PROBLEM_BY_ERROR.items()
            if isinstance(exc, error_type)
        )
        return HealthResponse(healthy=False, reason=problem.reason, hint=problem.hint)
    return HealthResponse(healthy=True, reason=None, hint=None)
