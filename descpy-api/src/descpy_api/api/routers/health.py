import asyncio
import logging
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends

from descpy_api.api.deps import get_process_runner, get_sqlite_base
from descpy_api.api.schemas.health import HealthResponse
from descpy_api.config import Settings, get_settings
from descpy_api.domain.errors import StorageError, ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb.adapter import get_adb_version
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.core.sqlite_base import SqliteBase
from descpy_api.infrastructure.scrcpy.adapter import get_scrcpy_version

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class Problem(NamedTuple):
    reason: str
    hint: str


# Shown to users, so these texts must not name internal tools.
PROBLEM_BY_ERROR: dict[type[Exception], Problem] = {
    ToolUnavailableError: Problem(
        reason="A required component is missing or damaged.",
        hint="Reinstall descpy, then try again.",
    ),
    ToolExecutionError: Problem(
        reason="A required component isn't working.",
        hint="Try again. If that doesn't help, reinstall descpy.",
    ),
    StorageError: Problem(
        reason="descpy can't open its saved data.",
        hint="Make sure that your disk isn't full, then try again. "
        "If that doesn't help, install the latest version of descpy.",
    ),
}


@router.get("/health")
async def health(
    settings: Annotated[Settings, Depends(get_settings)],
    runner: Annotated[ProcessRunner, Depends(get_process_runner)],
    storage: Annotated[SqliteBase, Depends(get_sqlite_base)],
) -> HealthResponse:
    """Report whether descpy is ready to mirror; an unhealthy result is also a 200."""
    # In parallel, so that slow checks together don't exceed the app's request timeout.
    results = await asyncio.gather(_check_tools(runner), storage.check(), return_exceptions=True)
    errors = [result for result in results if isinstance(result, BaseException)]
    for error in errors:
        if not isinstance(error, tuple(PROBLEM_BY_ERROR)):
            raise error
        logger.warning(
            "health check failed: %s (tools manifest: %s, data folder: %s)",
            error,
            settings.tools_manifest,
            settings.data_dir,
            exc_info=error,
        )
    if not errors:
        return HealthResponse(healthy=True, reason=None, hint=None)
    # A tool problem comes first, as mirroring can't work without the tools.
    problem = next(
        problem
        for error_type, problem in PROBLEM_BY_ERROR.items()
        if isinstance(errors[0], error_type)
    )
    return HealthResponse(healthy=False, reason=problem.reason, hint=problem.hint)


async def _check_tools(runner: ProcessRunner) -> None:
    scrcpy = runner.resolve("scrcpy")
    adb = runner.resolve("adb")
    await asyncio.gather(get_scrcpy_version(runner, scrcpy), get_adb_version(runner, adb))
