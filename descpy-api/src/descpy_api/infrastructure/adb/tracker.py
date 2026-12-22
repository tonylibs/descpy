"""Follow device changes with `adb track-devices -l` (see ADR-0005)."""

import asyncio
import logging
import re
from pathlib import Path
from typing import Protocol

from descpy_api.domain.devices.entities import Device
from descpy_api.domain.errors import ToolError, ToolExecutionError
from descpy_api.infrastructure.adb.adapter import (
    LIST_TIMEOUT_SECONDS,
    AttachedDevice,
    DeviceDetails,
    describe_devices,
    parse_device_lines,
)
from descpy_api.infrastructure.core.process_runner import OutputStream, ProcessRunner

logger = logging.getLogger(__name__)

# A connecting phone is reported offline for about 45 ms before it is ready.
SETTLE_SECONDS = 0.2
_LENGTH = re.compile(rb"[0-9a-fA-F]{4}")
_PARSE_ERROR = "adb track-devices output could not be parsed"


class TrackDecoder:
    """Split the output of `adb track-devices -l` into device lists.

    Each message is a four-digit hex length followed by lines as `adb devices -l` writes
    them. On Windows adb writes `\\r\\n` line ends, but the length counts only `\\n`.
    """

    def __init__(self) -> None:
        self._buffer = b""

    def feed(self, chunk: bytes) -> list[list[AttachedDevice]]:
        """Add output and return the device lists it completes; raises on bad output."""
        # Serials can't contain "\r", so every one is part of a line end.
        self._buffer += chunk.replace(b"\r", b"")
        lists = []
        while len(self._buffer) >= 4:
            if not _LENGTH.fullmatch(self._buffer[:4]):
                raise ToolExecutionError(_PARSE_ERROR)
            end = 4 + int(self._buffer[:4], 16)
            if len(self._buffer) < end:
                break
            payload, self._buffer = self._buffer[4:end], self._buffer[end:]
            lists.append(parse_device_lines(payload.decode("utf-8", errors="replace").split("\n")))
        return lists


class DeviceSource(Protocol):
    async def get(self) -> list[AttachedDevice] | None: ...

    def has_more(self) -> bool:
        """Whether `get` would return at once."""
        ...

    def close(self) -> None: ...


class DeviceTracker:
    """A running `adb track-devices -l`. Close it to stop adb."""

    def __init__(self, stream: OutputStream[list[AttachedDevice]]) -> None:
        self._stream = stream

    @classmethod
    async def start(cls, runner: ProcessRunner, path: Path) -> "DeviceTracker":
        return cls(
            await runner.stream(
                path, ["track-devices", "-l"], tool="adb", decode=TrackDecoder().feed
            )
        )

    async def get(self) -> list[AttachedDevice] | None:
        """Return the next device list, or None once adb has ended or was closed."""
        return await self._stream.get()

    def has_more(self) -> bool:
        return self._stream.has_more()

    def close(self) -> None:
        self._stream.close()


class DeviceFeed:
    """Named device lists from a tracker, without short states or repeats."""

    def __init__(
        self,
        source: DeviceSource,
        runner: ProcessRunner,
        adb: Path,
        *,
        settle: float | None = None,
    ) -> None:
        self._source = source
        self._runner = runner
        self._adb = adb
        self._settle = SETTLE_SECONDS if settle is None else settle
        # Items taken from the source but not handled yet.
        self._held: list[list[AttachedDevice] | ToolError | None] = []
        self._details: dict[str, DeviceDetails] = {}
        self._last: list[Device] | None = None
        self._closed = asyncio.Event()

    @classmethod
    async def open(
        cls,
        runner: ProcessRunner,
        adb: Path,
        *,
        timeout: float = LIST_TIMEOUT_SECONDS,
        settle: float | None = None,
    ) -> "DeviceFeed":
        """Start tracking and wait for the first list, so that errors come before a stream.

        Raises `ToolUnavailableError` when adb can't be started, and `ToolExecutionError`
        when it ends, prints unreadable output or sends nothing in time.
        """
        tracker = await DeviceTracker.start(runner, adb)
        feed = cls(tracker, runner, adb, settle=settle)
        try:
            first = await asyncio.wait_for(tracker.get(), timeout)
        except TimeoutError:
            feed.close()
            raise ToolExecutionError("adb track-devices command timed out") from None
        except ToolError:
            feed.close()
            raise
        if first is None:
            raise ToolExecutionError("adb track-devices command ended")
        feed._held.append(first)
        return feed

    async def next(self) -> list[Device] | None:
        """Wait for a list that differs from the last one; None once tracking has ended.

        A failure after the first list is logged and ends the feed.
        """
        try:
            while (attached := await self._next_settled()) is not None:
                devices, self._details = await describe_devices(
                    self._runner, self._adb, attached, self._details
                )
                if devices != self._last:
                    self._last = devices
                    return devices
        except ToolError as exc:
            logger.warning("stopped following device changes: %s", exc)
        self.close()
        return None

    def close(self) -> None:
        self._closed.set()
        self._source.close()

    async def _next_settled(self) -> list[AttachedDevice] | None:
        """Return the newest list some time after a change, so that short states pass.

        The wait starts with the first change, so steady changes can't hold lists back.
        """
        latest = await self._get()
        if latest is None:
            return None
        await asyncio.sleep(self._settle)
        while self._held or self._source.has_more():
            try:
                item = await self._get()
            except ToolError as exc:
                item = exc
            if not isinstance(item, list):
                # Report the newest list first; the end comes with the next call.
                self._held.append(item)
                break
            latest = item
        return latest

    async def _get(self) -> list[AttachedDevice] | None:
        if self._held:
            item = self._held.pop(0)
            if isinstance(item, ToolError):
                raise item
            return item
        if self._closed.is_set():
            return None
        getter = asyncio.ensure_future(self._source.get())
        closed = asyncio.ensure_future(self._closed.wait())
        await asyncio.wait({getter, closed}, return_when=asyncio.FIRST_COMPLETED)
        closed.cancel()
        if not getter.done():
            getter.cancel()
            return None
        return getter.result()
