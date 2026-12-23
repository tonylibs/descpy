"""Follow device changes through adb's server (see ADR-0005 and ADR-0015)."""

import asyncio
import logging
from typing import Protocol

from descpy_api.domain.devices.entities import Device
from descpy_api.domain.errors import ToolError, ToolExecutionError
from descpy_api.infrastructure.adb.adapter import (
    LIST_TIMEOUT_SECONDS,
    AttachedDevice,
    DeviceDetails,
    describe_devices,
    parse_devices,
)
from descpy_api.infrastructure.adb.server import AdbServer, MessageStream

logger = logging.getLogger(__name__)

# A connecting phone is reported offline for about 45 ms before it is ready.
SETTLE_SECONDS = 0.2


class DeviceSource(Protocol):
    async def get(self) -> list[AttachedDevice] | None: ...

    def has_more(self) -> bool:
        """Whether `get` would return at once."""
        ...

    def close(self) -> None: ...


class DeviceTracker:
    """The device lists that adb's server sends after each change. Close it to stop them."""

    def __init__(self, messages: MessageStream) -> None:
        self._messages = messages

    @classmethod
    async def start(cls, server: AdbServer) -> "DeviceTracker":
        return cls(await server.follow("host:track-devices-l", command="track-devices"))

    async def get(self) -> list[AttachedDevice] | None:
        """Return the next device list, or None once the server has ended or this was closed."""
        message = await self._messages.get()
        return None if message is None else parse_devices(message)

    def has_more(self) -> bool:
        return self._messages.has_more()

    def close(self) -> None:
        self._messages.close()


class DeviceFeed:
    """Named device lists from a tracker, without short states or repeats."""

    def __init__(
        self,
        source: DeviceSource,
        server: AdbServer,
        *,
        settle: float | None = None,
    ) -> None:
        self._source = source
        self._server = server
        self._settle = SETTLE_SECONDS if settle is None else settle
        # Items taken from the source but not handled yet.
        self._held: list[list[AttachedDevice] | ToolError | None] = []
        self._details: dict[str, DeviceDetails] = {}
        self._last: list[Device] | None = None
        self._closed = asyncio.Event()

    @classmethod
    async def open(
        cls,
        server: AdbServer,
        *,
        timeout: float = LIST_TIMEOUT_SECONDS,
        settle: float | None = None,
    ) -> "DeviceFeed":
        """Start tracking and wait for the first list, so that errors come before a stream.

        Raises `ToolUnavailableError` when adb can't be started, and `ToolExecutionError`
        when its server ends, sends something unreadable or nothing in time.
        """
        tracker = None
        try:
            async with asyncio.timeout(timeout):
                tracker = await DeviceTracker.start(server)
                first = await tracker.get()
            if first is None:
                raise ToolExecutionError("adb track-devices command ended")
        except BaseException as exc:
            if tracker is not None:
                tracker.close()
            if isinstance(exc, TimeoutError):
                raise ToolExecutionError("adb track-devices command timed out") from None
            raise
        feed = cls(tracker, server, settle=settle)
        feed._held.append(first)
        return feed

    async def next(self) -> list[Device] | None:
        """Wait for a list that differs from the last one; None once tracking has ended.

        A failure after the first list is logged and ends the feed.
        """
        try:
            while (attached := await self._next_settled()) is not None:
                devices, self._details = await describe_devices(
                    self._server, attached, self._details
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
