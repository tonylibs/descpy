from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Readiness to mirror; `reason` and `hint` are set only when unhealthy."""

    healthy: bool
    reason: str | None
    hint: str | None
