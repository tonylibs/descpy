"""Shared builder and compiler primitives for the grouped scrcpy Profiler."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Annotated, Any, Protocol, Self

from pydantic import BaseModel, Field

from descpy_api.domain.scrcpy.options import _I32_MAX, ScrcpyOptions

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler

PositiveI32 = Annotated[int, Field(ge=1, le=_I32_MAX)]


class _GroupBuilder[C: BaseModel]:
    """Standalone fluent sub-builder base for one Profiler config group."""

    def __init__(self, model_cls: type[C], initial: C | None = None) -> None:
        self._model_cls = model_cls
        self._config: C | None = initial

    def _update(self, **changes: object) -> None:
        if self._config is None:
            self._config = self._model_cls(**changes)
        else:
            data = self._config.model_dump()
            data.update(changes)
            self._config = self._model_cls.model_validate(data)

    def reset(self) -> Self:
        self._config = None
        return self

    def build(self) -> C | None:
        return self._config


class OptionsCompiler(Protocol):
    """Compiles a Profiler and accumulated option mapping into validated ScrcpyOptions."""

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> ScrcpyOptions: ...


class BaseOptionsCompiler:
    """Terminal link of the decorator chain: validates the accumulated option mapping."""

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> ScrcpyOptions:
        return ScrcpyOptions.model_validate(options)


class OptionsDecorator(ABC):
    """Base decorator: copies options, applies one group's setters, and forwards to delegate."""

    def __init__(self, delegate: OptionsCompiler) -> None:
        self._delegate = delegate

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> ScrcpyOptions:
        updated = dict(options)
        self._apply(profiler, updated)
        return self._delegate.compile(profiler, updated)

    @abstractmethod
    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None: ...
