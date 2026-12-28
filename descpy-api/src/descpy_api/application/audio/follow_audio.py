import asyncio
import logging

from descpy_api.application.apps.list_apps import ListApps
from descpy_api.domain.apps.ports import KnownApps
from descpy_api.domain.audio.entities import AudioUpdate, NowPlaying, SoundState
from descpy_api.domain.audio.ports import AudioChanges, MediaControl, SoundSwitch
from descpy_api.domain.errors import ToolError

logger = logging.getLogger(__name__)

# With the time that the phone needs to answer, what plays is at most about 2 seconds old.
POLL_SECONDS = 1.0


class FollowAudio:
    """Follow the sound of a phone and what plays on it; the caller closes the result."""

    def __init__(
        self, sound: SoundSwitch, media: MediaControl, known: KnownApps, list_apps: ListApps
    ) -> None:
        self._sound = sound
        self._media = media
        self._known = known
        self._list_apps = list_apps

    def execute(self, serial: str) -> AudioChanges:
        """Call it in an event loop, which then asks the phone while the sound plays."""
        return _AudioFeed(serial, self._sound, self._media, self._known, self._list_apps)


class _AudioFeed:
    def __init__(
        self,
        serial: str,
        sound: SoundSwitch,
        media: MediaControl,
        known: KnownApps,
        list_apps: ListApps,
    ) -> None:
        self._serial = serial
        self._sound = sound
        self._media = media
        self._known = known
        self._list_apps = list_apps
        self._now_playing: NowPlaying | None = None
        self._can_read = True
        self._last: AudioUpdate | None = None
        self._is_closed = False
        self._changed = asyncio.Event()
        self._sound_changed = asyncio.Event()
        self._loop = asyncio.get_running_loop()
        self._unfollow = sound.follow(serial, self._report_change)
        self._poll_task = asyncio.create_task(self._poll())
        self._list_task: asyncio.Task[None] | None = None

    async def next(self) -> AudioUpdate | None:
        while not self._is_closed:
            self._changed.clear()
            update = self._describe()
            if update != self._last:
                self._last = update
                return update
            await self._changed.wait()
        return None

    def close(self) -> None:
        if self._is_closed:
            return
        self._is_closed = True
        self._unfollow()
        self._poll_task.cancel()
        if self._list_task is not None:
            self._list_task.cancel()
        self._changed.set()

    def _describe(self) -> AudioUpdate:
        status = self._sound.status(self._serial)
        if status.state is not SoundState.PLAYING or self._now_playing is None:
            return AudioUpdate(status)
        return AudioUpdate(status, self._now_playing, self._app_name(self._now_playing.package))

    def _app_name(self, package: str) -> str | None:
        """Return None while the names are being listed, and the package if that didn't help."""
        app = self._known.find(self._serial, package)
        if app is not None:
            return app.name
        if self._list_task is None:
            self._list_task = asyncio.create_task(self._list_names())
        return package if self._list_task.done() else None

    async def _list_names(self) -> None:
        try:
            await self._list_apps.execute(self._serial)
        except ToolError as exc:
            logger.warning("could not list the apps to name the one that plays: %s", exc)
        # The task isn't done before this returns.
        self._loop.call_soon(self._changed.set)

    def _report_change(self) -> None:
        """Called in any thread."""
        try:
            self._loop.call_soon_threadsafe(self._wake)
        except RuntimeError:
            pass  # The event loop is closed, so nobody is waiting.

    def _wake(self) -> None:
        self._changed.set()
        self._sound_changed.set()

    async def _poll(self) -> None:
        while True:
            self._sound_changed.clear()
            is_playing = self._sound.status(self._serial).state is SoundState.PLAYING
            self._now_playing = await self._read() if is_playing else None
            self._changed.set()
            try:
                async with asyncio.timeout(POLL_SECONDS if is_playing else None):
                    await self._sound_changed.wait()
            except TimeoutError:
                pass  # Time to ask again.

    async def _read(self) -> NowPlaying | None:
        try:
            now_playing = await self._media.read_now_playing(self._serial)
        except ToolError as exc:
            if self._can_read:
                logger.warning("could not read what plays on the phone: %s", exc)
            self._can_read = False
            return None
        self._can_read = True
        return now_playing
