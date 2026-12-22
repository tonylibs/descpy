"""What the sidecar does when it stops."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from descpy_api.api.deps import get_phone_sound
from descpy_api.api.shutdown import end_streams_on_shutdown


@asynccontextmanager
async def lifespan(app: object) -> AsyncIterator[None]:
    """End open streams first, then the sound of the phones. Their windows stay open."""
    async with end_streams_on_shutdown(app):
        try:
            yield
        finally:
            await get_phone_sound().close()
