"""Shared builder and compiler primitives for the grouped scrcpy Profiler."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Protocol, Self

from pydantic import BaseModel

if TYPE_CHECKING:
    from descpy_api.domain.scrcpy.profiler.profiler import Profiler

GroupName = Literal["display", "virtual_display", "camera", "video", "audio", "window", "device"]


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
    """Translates a Profiler into scrcpy options, added to a copy of the given ones.

    `Profiler.to_scrcpy_options` validates the result.
    """

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> dict[str, Any]: ...


class BaseOptionsCompiler:
    """Innermost link of the decorator chain: starts from a copy of the given options."""

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> dict[str, Any]:
        return dict(options)


class OptionsDecorator(ABC):
    """Changes the options that the compiler it wraps has produced.

    The outermost decorator runs last, so one that wraps the default compiler sees what
    every group has set and has the final say.
    """

    def __init__(self, delegate: OptionsCompiler) -> None:
        self._delegate = delegate

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> dict[str, Any]:
        compiled = self._delegate.compile(profiler, options)
        self._apply(profiler, compiled)
        return compiled

    @abstractmethod
    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None: ...


class GroupOptionsDecorator[C: BaseModel](OptionsDecorator):
    """Adds the options of one Profiler group, if the group is present."""

    group: ClassVar[GroupName]

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        config: C | None = getattr(profiler, self.group)
        if config is not None:
            self._apply_group(config, options)

    @abstractmethod
    def _apply_group(self, config: C, options: dict[str, Any]) -> None: ...
