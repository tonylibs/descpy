"""Audio config, builder, and option decorator."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict

from descpy_api.domain.scrcpy.options import (
    AudioCodec,
    AudioOutputBufferMs,
    AudioSource,
    BitRate,
    BufferMs,
)
from descpy_api.domain.scrcpy.profiler._base import GroupOptionsDecorator, _GroupBuilder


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


class AudioOptionsDecorator(GroupOptionsDecorator[AudioConfig]):
    group = "audio"

    def _apply_group(self, config: AudioConfig, options: dict[str, Any]) -> None:
        if not config.enabled:
            options["no_audio"] = True
            return
        if config.source is not None:
            options["audio_source"] = config.source
        if config.codec is not None:
            options["audio_codec"] = config.codec
        if config.bit_rate is not None:
            options["audio_bit_rate"] = config.bit_rate
        if config.buffer_ms is not None:
            options["audio_buffer"] = config.buffer_ms
        if config.output_buffer_ms is not None:
            options["audio_output_buffer"] = config.output_buffer_ms
        if config.duplicate:
            options["audio_dup"] = True
        if config.required:
            options["require_audio"] = True
