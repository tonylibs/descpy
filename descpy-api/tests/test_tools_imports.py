"""The README documents these import paths for Python callers, so they must keep working."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from descpy_api.domain.scrcpy import options as canonical_options
from descpy_api.infrastructure.scrcpy import command as canonical_command
from descpy_api.tools import scrcpy_command, scrcpy_options


def test_readme_example_works(spawned):
    options = scrcpy_options.ScrcpyOptions(max_size=1024, no_audio=True, window_title="My phone")
    args = ["--max-size=1024", "--no-audio", "--window-title=My phone"]
    assert scrcpy_command.build_scrcpy_args(options) == args
    binary = Path("not-installed/scrcpy")
    command = scrcpy_command.build_scrcpy_command(binary, options)
    assert command == [str(binary), *args]
    assert "'--window-title=My phone'" in scrcpy_command.format_scrcpy_command(
        command, platform="posix"
    )
    assert spawned == []


def test_options_are_still_validated():
    with pytest.raises(ValidationError):
        scrcpy_options.ScrcpyOptions(max_size=-1)


@pytest.mark.parametrize(
    ("shim", "canonical"),
    [(scrcpy_options, canonical_options), (scrcpy_command, canonical_command)],
)
def test_names_are_those_of_the_new_modules(shim, canonical):
    for name in shim.__all__:
        assert getattr(shim, name) is getattr(canonical, name)
