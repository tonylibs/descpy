import asyncio
from pathlib import Path

import pytest

from descpy_api.application.scrcpy.get_version import GetScrcpyVersion
from descpy_api.domain.errors import ToolUnavailableError
from descpy_api.domain.scrcpy.entities import ScrcpyVersion

VERSION = ScrcpyVersion(version="5.0", path=Path("/opt/scrcpy/scrcpy").absolute())


class FakeProvider:
    """Answers with a fixed version or error, and counts the calls."""

    def __init__(self, reply: ScrcpyVersion | Exception):
        self.reply = reply
        self.calls = 0

    async def get_version(self) -> ScrcpyVersion:
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_returns_the_version_of_the_provider():
    provider = FakeProvider(VERSION)
    assert asyncio.run(GetScrcpyVersion(provider).execute()) == VERSION
    assert provider.calls == 1


def test_passes_on_the_error_of_the_provider():
    error = ToolUnavailableError("scrcpy unavailable: binary not found on PATH")
    with pytest.raises(ToolUnavailableError) as caught:
        asyncio.run(GetScrcpyVersion(FakeProvider(error)).execute())
    assert caught.value is error
