"""Immutable composition of compilation steps around an `OptionsCompiler`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Self

from descpy_api.domain.scrcpy.profiler._base import (
    BaseOptionsCompiler,
    OptionsCompiler,
    OptionsDecorator,
)
from descpy_api.domain.scrcpy.profiler.profiler import DEFAULT_OPTIONS_COMPILER, Profiler

OptionsHook = Callable[[Profiler, dict[str, Any]], None]


class OptionsPipeline:
    """An `OptionsCompiler` to which steps can be added without writing a decorator class.

    Adding a step returns a new pipeline, so a shared one never changes. The step added last
    runs last, and has the final say.
    """

    def __init__(self, compiler: OptionsCompiler) -> None:
        # A class has a `compile` too, but it can't be called without an object.
        if isinstance(compiler, type) or not callable(getattr(compiler, "compile", None)):
            raise TypeError(f"a pipeline needs an options compiler, not {compiler!r}")
        self._compiler = compiler

    @classmethod
    def default(cls) -> Self:
        """Start with the options of every Profiler group."""
        return cls(DEFAULT_OPTIONS_COMPILER)

    @classmethod
    def empty(cls) -> Self:
        """Start without any options of the Profiler."""
        return cls(BaseOptionsCompiler())

    def use(
        self, step: type[OptionsDecorator] | Callable[[OptionsCompiler], OptionsCompiler]
    ) -> Self:
        """Add a decorator class, or a function that wraps the compiler it is given."""
        if not callable(step):
            raise TypeError(f"a pipeline step must be a class or a function, not {step!r}")
        return type(self)(step(self._compiler))

    def hook(self, function: OptionsHook) -> Self:
        """Add a function that changes the compiled options in place."""
        if not callable(function):
            raise TypeError(f"a pipeline hook must be a function, not {function!r}")
        return self.use(lambda compiler: _HookDecorator(compiler, function))

    def compile(self, profiler: Profiler, options: dict[str, Any]) -> dict[str, Any]:
        return self._compiler.compile(profiler, options)


class _HookDecorator(OptionsDecorator):
    """Lets a function change the options."""

    def __init__(self, delegate: OptionsCompiler, function: OptionsHook) -> None:
        super().__init__(delegate)
        self._function = function

    def _apply(self, profiler: Profiler, options: dict[str, Any]) -> None:
        self._function(profiler, options)
