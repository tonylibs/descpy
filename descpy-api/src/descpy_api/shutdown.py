"""End open streams when the sidecar is asked to stop (see ADR-0004).

uvicorn waits for open responses before it runs the app's shutdown code, so an endless
stream would keep the sidecar running and stop `fastapi dev` from reloading. The lifespan
therefore wraps the signal handlers that uvicorn installed before the app started.
"""

import asyncio
import logging
import signal
import sys
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import AbstractContextManager, asynccontextmanager, contextmanager
from types import FrameType
from typing import Any

logger = logging.getLogger(__name__)

_SIGNALS = (
    (signal.SIGINT, signal.SIGTERM, signal.SIGBREAK)
    if sys.platform == "win32"
    else (signal.SIGINT, signal.SIGTERM)
)

type _Handler = Callable[[int, FrameType | None], Any]


class _OpenStreams:
    """The callbacks that end the streams that are open now."""

    def __init__(self) -> None:
        self._enders: set[Callable[[], None]] = set()

    @contextmanager
    def ended_by(self, end: Callable[[], None]) -> Iterator[None]:
        self._enders.add(end)
        try:
            yield
        finally:
            self._enders.discard(end)

    def end_all(self) -> None:
        for end in list(self._enders):
            end()


_open_streams = _OpenStreams()


def end_on_shutdown(end: Callable[[], None]) -> AbstractContextManager[None]:
    """Call `end` if the sidecar is asked to stop while the `with` block runs."""
    return _open_streams.ended_by(end)


@asynccontextmanager
async def end_streams_on_shutdown(_app: object) -> AsyncIterator[None]:
    """Lifespan that ends open streams before uvicorn waits for them."""
    # Python allows signal handlers only in the main thread; TestClient uses another.
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    loop = asyncio.get_running_loop()
    installed = {sig: signal.getsignal(sig) for sig in _SIGNALS}
    wrapped = {sig: handler for sig, handler in installed.items() if callable(handler)}
    for sig, handler in wrapped.items():
        signal.signal(sig, _ending_streams_first(handler, loop))
    try:
        yield
    finally:
        for sig, handler in wrapped.items():
            signal.signal(sig, handler)


def _ending_streams_first(handler: _Handler, loop: asyncio.AbstractEventLoop) -> _Handler:
    def handle(sig: int, frame: FrameType | None) -> Any:
        logger.info("ending open streams before shutdown")
        loop.call_soon_threadsafe(_open_streams.end_all)
        return handler(sig, frame)

    return handle
