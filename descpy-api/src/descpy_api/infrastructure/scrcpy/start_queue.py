import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from math import inf
from time import monotonic

# scrcpy needs up to 0.3 seconds to copy its server to an emulator. Before that, a missing
# file doesn't mean that the server runs.
COPY_SECONDS = 1.0
# The server took up to 3 seconds to run on an emulator that had just booted. The app gives
# up on Mirror and Dex after 10.
LONGEST_START_SECONDS = 6.0


class StartQueue:
    """Lets scrcpy start on a device only when the start before it is over.

    Every scrcpy that connects, also to list something, copies its server to the same file
    on the device, and deletes the file once the server runs. A scrcpy that starts in
    between finds no file and fails. Once it runs, it doesn't need the file any more.
    """

    def __init__(self) -> None:
        self._locks: defaultdict[str | None, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last_starts: dict[str | None, float] = {}

    async def wait_for_turn(
        self, serial: str | None, wait_for_server: Callable[[], Awaitable[None]]
    ) -> None:
        """Return when scrcpy may start on the device, in the order of the calls.

        `wait_for_server` returns when the file is gone. It is called only if the last start
        may still need the file.
        """
        async with self._locks[serial]:
            elapsed = monotonic() - self._last_starts.get(serial, -inf)
            if elapsed < LONGEST_START_SECONDS:
                await asyncio.sleep(max(0, COPY_SECONDS - elapsed))
                await wait_for_server()
            self._last_starts[serial] = monotonic()
