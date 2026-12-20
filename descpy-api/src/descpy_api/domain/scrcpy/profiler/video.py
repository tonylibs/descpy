"""Video config, builder, and option decorator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import (
    U16,
    BitRate,
    BufferMs,
    NonNegFloat32,
    VideoCodec,
)
from descpy_api.domain.scrcpy.profiler._base import OptionsDecorator, _GroupBuilder

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler


class VideoConfig(BaseModel):
    """Video stream enablement and encoding settings."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    enabled: bool = True
    max_size: U16 | None = None
    bit_rate: BitRate | None = None
    max_fps: NonNegFloat32 | None = None
    codec: VideoCodec | None = None
    buffer_ms: BufferMs | None = None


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

    def max_fps(self, value: float | int | None) -> Self:
        self._update(max_fps=value)
        return self

    def codec(self, value: VideoCodec | None) -> Self:
        self._update(codec=value)
        return self

    def buffer_ms(self, value: int | None) -> Self:
        self._update(buffer_ms=value)
        return self


class VideoOptionsDecorator(OptionsDecorator):
    """Applies `profiler.video` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        video = profiler.video
        if video is None:
            return
        if not video.enabled:
            options["no_video"] = True
            return
        if video.max_size is not None:
            options["max_size"] = video.max_size
        if video.bit_rate is not None:
            options["video_bit_rate"] = video.bit_rate
        if video.max_fps is not None:
            options["max_fps"] = video.max_fps
        if video.codec is not None:
            options["video_codec"] = video.codec
        if video.buffer_ms is not None:
            options["video_buffer"] = video.buffer_ms
