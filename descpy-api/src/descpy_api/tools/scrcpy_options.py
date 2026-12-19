"""Documented import path of the option model, kept for outside callers."""

from descpy_api.domain.scrcpy.options import (
    CLI_OPTIONS,
    SCRCPY_CLI_VERSION,
    CliOption,
    ScrcpyOptions,
    reject_nul,
)

__all__ = ["CLI_OPTIONS", "SCRCPY_CLI_VERSION", "CliOption", "ScrcpyOptions", "reject_nul"]
