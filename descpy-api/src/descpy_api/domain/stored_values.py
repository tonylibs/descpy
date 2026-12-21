"""Helpers for reading stored settings that may no longer be valid."""

from enum import StrEnum


def enum_or_default[E: StrEnum](enum_type: type[E], value: object, default: E) -> E:
    """Return the member of `enum_type` for a stored value, or `default` if there is none."""
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError:
            return default
    return default
