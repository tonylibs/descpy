from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class MirrorRequest(BaseModel):
    """The device to mirror, by its serial from `GET /devices`."""

    model_config = ConfigDict(extra="forbid")

    serial: Annotated[str, Field(pattern=r"^[^\x00]+$")]
