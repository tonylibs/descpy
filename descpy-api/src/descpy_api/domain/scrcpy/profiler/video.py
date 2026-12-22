"""Video config, builder, and option decorator."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import (
    U16,
    BitRate,
    BufferMs,
    NonNegFloat32,
    Orientation,
    VideoCodec,
)
from descpy_api.domain.scrcpy.profiler._base import GroupOptionsDecorator, _GroupBuilder


class VideoConfig(BaseModel):
    """Video stream enablement and encoding settings."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    enabled: bool = True
    max_size: U16 | None = None
    bit_rate: BitRate | None = None
    max_fps: NonNegFloat32 | None = None
    codec: VideoCodec | None = None
    buffer_ms: BufferMs | None = None
    orientation: Orientation | None = None


class VideoBuilder(_GroupBuilder[VideoConfig]):
    def __init__(self, initial: VideoConfig | None = None) -> None:
        super().__init__(VideoConfig, initial)

    def enabled(self, value: bool = True) -> Self:
        self._update(enabled=value)
        return self

    def max_size(self, value: int | None) -> Self:
        self._update(max_size=value)
        return self

    def bit_rate(self, value: BitRate | None) -> Self:
        self._update(bit_rate=value)
        return self

    def max_fps(self, value: float | None) -> Self:
        self._update(max_fps=value)
        return self

    def codec(self, value: VideoCodec | None) -> Self:
        self._update(codec=value)
        return self

    def buffer_ms(self, value: int | None) -> Self:
        self._update(buffer_ms=value)
        return self

    def orientation(self, value: Orientation | None) -> Self:
        self._update(orientation=value)
        return self


class VideoOptionsDecorator(GroupOptionsDecorator[VideoConfig]):
    group = "video"

    def _apply_group(self, config: VideoConfig, options: dict[str, Any]) -> None:
        if not config.enabled:
            options["no_video"] = True
            return
        if config.max_size is not None:
            options["max_size"] = config.max_size
        if config.bit_rate is not None:
            options["video_bit_rate"] = config.bit_rate
        if config.max_fps is not None:
            options["max_fps"] = config.max_fps
        if config.codec is not None:
            options["video_codec"] = config.codec
        if config.buffer_ms is not None:
            options["video_buffer"] = config.buffer_ms
        if config.orientation is not None:
            options["orientation"] = config.orientation
