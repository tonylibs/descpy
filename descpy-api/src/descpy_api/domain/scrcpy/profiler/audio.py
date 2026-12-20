"""Audio config, builder, and option decorator."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import (
    AudioCodec,
    AudioOutputBufferMs,
    AudioSource,
    BitRate,
    BufferMs,
)
from descpy_api.domain.scrcpy.profiler._base import OptionsDecorator, _GroupBuilder

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler


class AudioConfig(BaseModel):
    """Audio stream enablement and capture/encoding settings."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    enabled: bool = True
    source: AudioSource | None = None
    codec: AudioCodec | None = None
    bit_rate: BitRate | None = None
    buffer_ms: BufferMs | None = None
    output_buffer_ms: AudioOutputBufferMs | None = None
    duplicate: bool = False
    required: bool = False


class AudioBuilder(_GroupBuilder[AudioConfig]):
    def __init__(self, initial: AudioConfig | None = None) -> None:
        super().__init__(AudioConfig, initial)

    def enabled(self, value: bool = True) -> Self:
        self._update(enabled=value)
        return self

    def source(self, value: AudioSource | None) -> Self:
        self._update(source=value)
        return self

    def codec(self, value: AudioCodec | None) -> Self:
        self._update(codec=value)
        return self

    def bit_rate(self, value: BitRate | None) -> Self:
        self._update(bit_rate=value)
        return self

    def buffer_ms(self, value: int | None) -> Self:
        self._update(buffer_ms=value)
        return self

    def output_buffer_ms(self, value: int | None) -> Self:
        self._update(output_buffer_ms=value)
        return self

    def duplicate(self, value: bool = True) -> Self:
        self._update(duplicate=value)
        return self

    def required(self, value: bool = True) -> Self:
        self._update(required=value)
        return self


class AudioOptionsDecorator(OptionsDecorator):
    """Applies `profiler.audio` setters and forwards to its delegate."""

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        audio = profiler.audio
        if audio is None:
            return
        if not audio.enabled:
            options["no_audio"] = True
            return
        if audio.source is not None:
            options["audio_source"] = audio.source
        if audio.codec is not None:
            options["audio_codec"] = audio.codec
        if audio.bit_rate is not None:
            options["audio_bit_rate"] = audio.bit_rate
        if audio.buffer_ms is not None:
            options["audio_buffer"] = audio.buffer_ms
        if audio.output_buffer_ms is not None:
            options["audio_output_buffer"] = audio.output_buffer_ms
        if audio.duplicate:
            options["audio_dup"] = True
        if audio.required:
            options["require_audio"] = True
