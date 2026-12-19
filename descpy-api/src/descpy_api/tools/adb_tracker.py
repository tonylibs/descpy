"""Follow device changes with `adb track-devices -l` (see ADR-0005)."""

import asyncio
import logging
import re
import subprocess
import threading
from pathlib import Path
from typing import IO, Protocol

from descpy_api.tools.adb import (
    LIST_TIMEOUT_SECONDS,
    AttachedDevice,
    Device,
    name_devices,
    parse_device_lines,
)
from descpy_api.tools.errors import ToolError, ToolExecutionError, ToolUnavailableError
from descpy_api.tools.process import NO_WINDOW_FLAGS

logger = logging.getLogger(__name__)

# A connecting phone is reported offline for about 45 ms before it is ready.
SETTLE_SECONDS = 0.2
_READ_SIZE = 4096
_LENGTH = re.compile(rb"[0-9a-fA-F]{4}")
_PARSE_ERROR = "adb track-devices output could not be parsed"

type _Item = list[AttachedDevice] | ToolExecutionError | None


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

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self._process = process
        self._queue: asyncio.Queue[_Item] = asyncio.Queue()
        self._ended = False

    @classmethod
    async def start(cls, path: Path) -> "DeviceTracker":
        process = await asyncio.to_thread(_start_tracker, path)
        tracker = cls(process)
        assert process.stdout is not None
        threading.Thread(
            target=_read_lists,
            args=(process, process.stdout, asyncio.get_running_loop(), tracker._queue),
            name="adb-tracker",
            daemon=True,
        ).start()
        return tracker

    async def get(self) -> list[AttachedDevice] | None:
        """Return the next device list, or None once adb has ended or was closed."""
        if self._ended:
            return None
        item = await self._queue.get()
        if isinstance(item, ToolExecutionError):
            raise item
        if item is None:
            self._ended = True
        return item

    def has_more(self) -> bool:
        return not self._ended and not self._queue.empty()

    def close(self) -> None:
        """Stop adb without waiting; the reading thread waits for it."""
        self._process.kill()
        self._queue.put_nowait(None)


def _start_tracker(path: Path) -> subprocess.Popen[bytes]:
    try:
        return subprocess.Popen(
            [str(path.resolve()), "track-devices", "-l"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            # adb prints server notices to stderr, and nobody reads them.
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW_FLAGS,
        )
    except OSError as exc:
        raise ToolUnavailableError("adb unavailable: binary could not be started") from exc


def _read_lists(
    process: subprocess.Popen[bytes],
    stdout: IO[bytes],
    loop: asyncio.AbstractEventLoop,
    queue: asyncio.Queue[_Item],
) -> None:
    """Hand every device list to the event loop, and None once adb has ended."""

    def put(item: _Item) -> None:
        try:
            loop.call_soon_threadsafe(queue.put_nowait, item)
        except RuntimeError:
            pass  # The event loop is closed, so nobody is waiting.

    decoder = TrackDecoder()
    try:
        while chunk := stdout.read1(_READ_SIZE):  # type: ignore[attr-defined]
            for devices in decoder.feed(chunk):
                put(devices)
    except ToolExecutionError as exc:
        put(exc)
        process.kill()
    finally:
        stdout.close()
        # Waiting keeps an ended adb from staying a zombie on POSIX.
        process.wait()
        put(None)


class DeviceFeed:
    """Named device lists from a tracker, without short states or repeats."""

    def __init__(self, source: DeviceSource, adb: Path, *, settle: float | None = None):
        self._source = source
        self._adb = adb
        self._settle = SETTLE_SECONDS if settle is None else settle
        # Items taken from the source but not handled yet.
        self._held: list[_Item | ToolError] = []
        self._own_names: dict[str, str] = {}
        self._last: list[Device] | None = None
        self._closed = asyncio.Event()

    @classmethod
    async def open(
        cls,
        adb: Path,
        *,
        timeout: float = LIST_TIMEOUT_SECONDS,
        settle: float | None = None,
    ) -> "DeviceFeed":
        """Start tracking and wait for the first list, so that errors come before a stream.

        Raises `ToolUnavailableError` when adb can't be started, and `ToolExecutionError`
        when it ends, prints unreadable output or sends nothing in time.
        """
        tracker = await DeviceTracker.start(adb)
        feed = cls(tracker, adb, settle=settle)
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
                devices, self._own_names = await name_devices(self._adb, attached, self._own_names)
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
