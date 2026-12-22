"""Camera capture config, builder, and option decorator."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import CameraAR, CameraFacing
from descpy_api.domain.scrcpy.profiler._base import GroupOptionsDecorator, _GroupBuilder


class CameraConfig(BaseModel):
    """Shows a camera of the device instead of a display. scrcpy picks what isn't set."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    facing: CameraFacing | None = None
    aspect_ratio: CameraAR | None = None


class CameraBuilder(_GroupBuilder[CameraConfig]):
    def __init__(self, initial: CameraConfig | None = None) -> None:
        super().__init__(CameraConfig, initial)

    def facing(self, value: CameraFacing | None) -> Self:
        self._update(facing=value)
        return self

    def aspect_ratio(self, value: str | None) -> Self:
        self._update(aspect_ratio=value)
        return self


class CameraOptionsDecorator(GroupOptionsDecorator[CameraConfig]):
    group = "camera"

    def _apply_group(self, config: CameraConfig, options: dict[str, Any]) -> None:
        options["video_source"] = "camera"
        if config.facing is not None:
            options["camera_facing"] = config.facing
        if config.aspect_ratio is not None:
            options["camera_ar"] = config.aspect_ratio
