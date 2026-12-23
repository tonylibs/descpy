"""Starts of scrcpy on one device wait until the start before them is over."""

import asyncio
import json

import pytest

from descpy_api.domain.errors import ToolUnavailableError
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.adb.adapter import ANDROID_VERSION_COMMAND
from descpy_api.infrastructure.adb.server import AdbServer
from descpy_api.infrastructure.adb.sleeping_apps import LIST_SLEEPING
from descpy_api.infrastructure.core.process_runner import ProcessRunner
from descpy_api.infrastructure.scrcpy import start_queue
from descpy_api.infrastructure.scrcpy.adapter import WAIT_FOR_SERVER, ScrcpyAdapter
from descpy_api.infrastructure.scrcpy.phone_sound import PhoneSound
from descpy_api.infrastructure.scrcpy.start_queue import StartQueue

SERIAL = "1A2B3C4D"
OTHER_SERIAL = "5E6F7A8B"
BOTH_LISTS = """\
List of apps:
 * Chrome                         com.android.chrome
INFO: List of displays:
    --display-id=0    (1080x2400)
"""


@pytest.fixture
def allow_waiting(monkeypatch):
    """Wait as in the real sidecar, but not for the copy."""
    monkeypatch.setattr(start_queue, "LONGEST_START_SECONDS", 60)
    monkeypatch.setattr(start_queue, "COPY_SECONDS", 0)


class Server:
    """The scrcpy server of the last start, which runs once `runs` is set."""

    def __init__(self) -> None:
        self.runs = asyncio.Event()
        self.waits = 0

    async def wait(self) -> None:
        self.waits += 1
        await self.runs.wait()


async def let_others_run() -> None:
    for _ in range(10):
        await asyncio.sleep(0)


@pytest.mark.anyio
async def test_the_first_start_does_not_wait(allow_waiting):
    server = Server()
    server.runs.set()
    await StartQueue().wait_for_turn(SERIAL, server.wait)
    assert server.waits == 0


@pytest.mark.anyio
async def test_starts_wait_for_the_server_in_order(allow_waiting):
    queue, server, started = StartQueue(), Server(), []

    async def start(name: str) -> None:
        await queue.wait_for_turn(SERIAL, server.wait)
        started.append(name)

    async with asyncio.TaskGroup() as tasks:
        for name in ("first", "second", "third"):
            tasks.create_task(start(name))
        await let_others_run()
        # The third one doesn't even look before the second one has started.
        assert (started, server.waits) == (["first"], 1)
        server.runs.set()
    assert started == ["first", "second", "third"]
    assert server.waits == 2


@pytest.mark.anyio
async def test_devices_do_not_wait_for_each_other(allow_waiting):
    queue, server = StartQueue(), Server()
    server.runs.set()
    await queue.wait_for_turn(SERIAL, server.wait)
    await queue.wait_for_turn(OTHER_SERIAL, server.wait)
    assert server.waits == 0


@pytest.mark.anyio
async def test_waits_for_the_copy_and_not_after_the_longest_start(monkeypatch):
    now, sleeps = 100.0, []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(start_queue, "LONGEST_START_SECONDS", 6)
    monkeypatch.setattr(start_queue, "COPY_SECONDS", 1)
    monkeypatch.setattr(start_queue, "monotonic", lambda: now)
    monkeypatch.setattr(start_queue.asyncio, "sleep", sleep)
    queue, server = StartQueue(), Server()
    server.runs.set()

    # The third start is two seconds after the second one, and the fourth six more.
    for step in (0, 0.25, 2, 6):
        now += step
        await queue.wait_for_turn(SERIAL, server.wait)

    assert sleeps == [0.75, 0]
    assert server.waits == 2


@pytest.fixture
def make_adapter(tmp_path, fake_adb):
    def make(scrcpy, adb=None):
        manifest = tmp_path / "tools.json"
        tools = {"scrcpy": scrcpy, "adb": adb or fake_adb()}
        manifest.write_text(json.dumps({k: {"path": str(v)} for k, v in tools.items()}))
        runner = ProcessRunner(manifest)
        return ScrcpyAdapter(runner, AdbServer(runner), StartQueue(), PhoneSound())

    return make


def tools(steps) -> list[str]:
    """Return what was started: "wait" for the look at the device, or "scrcpy".

    The questions for sleeping apps and for the Android version are left out, as they need
    no turn.
    """
    return [
        "wait" if step == (SERIAL, WAIT_FOR_SERVER) else "scrcpy"
        for step in steps()
        if step[-1] not in (LIST_SLEEPING, ANDROID_VERSION_COMMAND)
    ]


STARTS = {
    "launch": lambda adapter: adapter.launch(ScrcpyOptions(serial=SERIAL, no_audio=True)),
    "watched launch": lambda adapter: adapter.launch_watched(ScrcpyOptions(serial=SERIAL)),
    "displays": lambda adapter: adapter.list_displays(SERIAL),
    "apps": lambda adapter: adapter.list_apps(SERIAL),
}


@pytest.mark.anyio
@pytest.mark.parametrize("start", STARTS.values(), ids=STARTS.keys())
async def test_every_start_waits_for_the_one_before(
    allow_waiting, make_adapter, fake_executable, steps, start
):
    # The fake adb fails when it is asked to wait, which must not stop scrcpy.
    adapter = make_adapter(fake_executable(BOTH_LISTS))
    await start(adapter)
    await start(adapter)
    assert tools(steps) == ["scrcpy", "wait", "scrcpy"]


@pytest.mark.anyio
@pytest.mark.parametrize("start", STARTS.values(), ids=STARTS.keys())
async def test_a_missing_tool_is_reported_without_waiting(
    allow_waiting, make_adapter, fake_executable, tmp_path, steps, start
):
    scrcpy = fake_executable(BOTH_LISTS)
    adapter = make_adapter(scrcpy)
    await start(adapter)
    scrcpy.unlink()
    with pytest.raises(ToolUnavailableError):
        await start(adapter)
    assert tools(steps) == ["scrcpy"]


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("POST", "/apps/run", {"serial": SERIAL, "package": "com.android.chrome"}),
        ("POST", "/mirror/run", {"serial": SERIAL}),
        ("POST", "/dex/run", {"serial": SERIAL}),
        ("POST", "/camera/run", {"serial": SERIAL}),
        ("GET", f"/devices/{SERIAL}/displays", None),
        ("GET", f"/devices/{SERIAL}/apps", None),
    ],
)
def test_all_requests_share_one_queue(
    allow_waiting, client, use_manifest, fake_adb, fake_executable, steps, method, url, body
):
    adb = fake_adb(androids={SERIAL: {"output": "31\n12"}})
    use_manifest(binary=fake_executable(BOTH_LISTS), adb=adb)
    client.get(f"/devices/{SERIAL}/apps")
    client.request(method, url, json=body)
    # The sound of a window waits for its turn after that.
    assert tools(steps)[:3] == ["scrcpy", "wait", "scrcpy"]
