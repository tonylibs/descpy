import asyncio
import logging
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends

from descpy_api.api.deps import get_process_runner
from descpy_api.api.schemas.health import HealthResponse
from descpy_api.config import Settings, get_settings
from descpy_api.domain.errors import ToolError, ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb.adapter import get_adb_version
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy.adapter import get_scrcpy_version

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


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
async def health(
    settings: Annotated[Settings, Depends(get_settings)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
) -> HealthResponse:
    """Report whether descpy is ready to mirror; an unhealthy result is also a 200."""
    try:
        scrcpy = runner.resolve("scrcpy")
        adb = runner.resolve("adb")
        # In parallel, so that two slow tools don't exceed the app's request timeout.
        await asyncio.gather(get_scrcpy_version(runner, scrcpy), get_adb_version(runner, adb))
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
