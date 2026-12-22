"""Helpers for reading stored settings that may no longer be valid."""

from enum import Enum


def enum_or_default[E: Enum](enum_type: type[E], value: object, default: E) -> E:
    """Return the member of `enum_type` for a stored value, or `default` if there is none."""
    # True equals 1, so it could pass for a number.
    if isinstance(value, bool):
        return default
    try:
        return enum_type(value)
    except ValueError:
        return default
