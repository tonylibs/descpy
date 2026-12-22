import asyncio
import logging
import subprocess
import sys

import pytest

from descpy_api.domain.devices.entities import AndroidVersion, Device, DeviceState
from descpy_api.domain.errors import ToolExecutionError, ToolUnavailableError
from descpy_api.infrastructure.adb.adapter import AttachedDevice
from descpy_api.infrastructure.adb.tracker import DeviceFeed, DeviceTracker, TrackDecoder
from descpy_api.infrastructure.core.process_runner import ProcessRunner

RUNNER = ProcessRunner()
SERIAL = "adb-R5CT1234-O3kYuP._adb-tls-connect._tcp"
# As adb 37.0.1 writes it on Windows: the length counts only "\n".
RECORDED = (
    b"0000"
    b"0041adb-R5CT1234-O3kYuP._adb-tls-connect._tcp offline transport_id:1\r\n"
    b"006badb-R5CT1234-O3kYuP._adb-tls-connect._tcp device product:pa3qxxx model:SM_S938B"
    b" device:pa3q transport_id:1\r\n"
)
READY_LINE = "1A2B3C4D       device product:shiba model:Pixel_8 device:shiba transport_id:1"
OTHER_LINE = "5E6F           unauthorized transport_id:2"

PIXEL = Device(name="Pixel 8", serial="1A2B3C4D", state=DeviceState.READY)
SETTLE = 0.2


def attached(serial, state=DeviceState.READY, model=None):
    return AttachedDevice(serial=serial, state=state, model=model)


RECORDED_LISTS = [
    [],
    [attached(SERIAL, DeviceState.OFFLINE)],
    [attached(SERIAL, model="SM_S938B")],
]


def test_decoder_reads_recorded_output():
    assert TrackDecoder().feed(RECORDED) == RECORDED_LISTS


def test_decoder_reads_unix_line_ends():
    assert TrackDecoder().feed(RECORDED.replace(b"\r\n", b"\n")) == RECORDED_LISTS


def test_decoder_reads_several_devices_in_one_message():
    payload = f"{READY_LINE}\n{OTHER_LINE}\n".encode()
    assert TrackDecoder().feed(b"%04x" % len(payload) + payload) == [
        [attached("1A2B3C4D", model="Pixel_8"), attached("5E6F", DeviceState.UNAUTHORIZED)]
    ]


@pytest.mark.parametrize("split", range(1, len(RECORDED)))
def test_decoder_reads_messages_split_anywhere(split):
    decoder = TrackDecoder()
    assert decoder.feed(RECORDED[:split]) + decoder.feed(RECORDED[split:]) == RECORDED_LISTS


def test_decoder_reads_one_byte_at_a_time():
    decoder = TrackDecoder()
    lists = [found for i in range(len(RECORDED)) for found in decoder.feed(RECORDED[i : i + 1])]
    assert lists == RECORDED_LISTS


@pytest.mark.parametrize("data", [b"zzzz", b"0x10", b"+010", b" 010", b"Hello world"])
def test_decoder_rejects_an_invalid_length(data):
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        TrackDecoder().feed(data)


# The tracker process


@pytest.mark.anyio
async def test_tracker_reports_lists_until_adb_ends(fake_adb, fake_tracker):
    tracker = fake_tracker()
    process = await DeviceTracker.start(RUNNER, fake_adb(tracker=tracker))
    try:
        tracker.send(READY_LINE, newline="\r\n")
        assert await process.get() == [attached("1A2B3C4D", model="Pixel_8")]
        tracker.send()
        assert await process.get() == []
        tracker.end()
        assert await process.get() is None
        assert await process.get() is None
    finally:
        process.close()


@pytest.mark.anyio
async def test_tracker_reports_unreadable_output(fake_adb, fake_tracker):
    tracker = fake_tracker()
    process = await DeviceTracker.start(RUNNER, fake_adb(tracker=tracker))
    try:
        tracker.send_raw(b"private output")
        with pytest.raises(ToolExecutionError, match="could not be parsed") as caught:
            await process.get()
        assert "private" not in str(caught.value)
    finally:
        process.close()


@pytest.mark.anyio
async def test_tracker_hides_console_and_closes_stdin(fake_adb, fake_tracker, spawned):
    tracker = fake_tracker()
    process = await DeviceTracker.start(RUNNER, fake_adb(tracker=tracker))
    process.close()
    [(args, kwargs, _process)] = spawned
    assert args[0][1:] == ["track-devices", "-l"]
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stderr"] is subprocess.DEVNULL
    expected_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    assert kwargs["creationflags"] == expected_flags


@pytest.mark.anyio
async def test_closing_the_tracker_ends_adb_at_once(fake_adb, fake_tracker, spawned):
    tracker = fake_tracker()
    process = await DeviceTracker.start(RUNNER, fake_adb(tracker=tracker))
    tracker.send(READY_LINE)
    await process.get()
    process.close()
    assert await asyncio.wait_for(process.get(), 1) is None
    [(_args, _kwargs, child)] = spawned
    assert child.wait(timeout=5) is not None


@pytest.mark.anyio
async def test_missing_adb_is_unavailable(tmp_path):
    with pytest.raises(ToolUnavailableError, match="adb unavailable"):
        await DeviceTracker.start(RUNNER, tmp_path / "missing.exe")


# The device feed


@pytest.mark.anyio
async def test_feed_starts_with_the_named_devices(fake_adb, fake_tracker):
    tracker = fake_tracker()
    tracker.send(OTHER_LINE, READY_LINE)
    binary = fake_adb(tracker=tracker, names={"1A2B3C4D": {"output": "Work phone"}})
    feed = await DeviceFeed.open(RUNNER, binary, settle=0)
    try:
        assert await feed.next() == [
            Device(name="Work phone", serial="1A2B3C4D", state=DeviceState.READY),
            Device(name="5E6F", serial="5E6F", state=DeviceState.UNAUTHORIZED),
        ]
    finally:
        feed.close()


@pytest.mark.anyio
async def test_feed_fails_without_a_first_list(fake_adb, fake_tracker, spawned):
    feed = DeviceFeed.open(RUNNER, fake_adb(tracker=fake_tracker()), timeout=0.3)
    with pytest.raises(ToolExecutionError, match="adb track-devices command timed out"):
        await feed
    [(_args, _kwargs, child)] = spawned
    assert child.wait(timeout=5) is not None


@pytest.mark.anyio
async def test_feed_fails_when_adb_ends_at_once(fake_adb, fake_tracker):
    tracker = fake_tracker()
    tracker.end(1)
    with pytest.raises(ToolExecutionError, match="adb track-devices command ended"):
        await DeviceFeed.open(RUNNER, fake_adb(tracker=tracker))


@pytest.mark.anyio
async def test_feed_fails_on_unreadable_first_output(fake_adb, fake_tracker):
    tracker = fake_tracker()
    tracker.send_raw(b"private output")
    with pytest.raises(ToolExecutionError, match="could not be parsed"):
        await DeviceFeed.open(RUNNER, fake_adb(tracker=tracker))


@pytest.mark.anyio
async def test_missing_adb_fails_the_feed(tmp_path):
    with pytest.raises(ToolUnavailableError):
        await DeviceFeed.open(RUNNER, tmp_path / "missing.exe")


@pytest.mark.anyio
async def test_feed_ends_and_logs_unreadable_later_output(fake_adb, fake_tracker, caplog):
    tracker = fake_tracker()
    tracker.send()
    feed = await DeviceFeed.open(RUNNER, fake_adb(tracker=tracker), settle=0)
    try:
        assert await feed.next() == []
        tracker.send_raw(b"zzzz")
        assert await feed.next() is None
        assert any("could not be parsed" in r.getMessage() for r in caplog.records)
    finally:
        feed.close()


class Source:
    """Hands the feed lists in place of a tracker process."""

    def __init__(self):
        self.queue = asyncio.Queue()
        self.closed = False

    def put(self, *items):
        for item in items:
            self.queue.put_nowait(item)

    async def get(self):
        item = await self.queue.get()
        if isinstance(item, Exception):
            raise item
        return item

    def has_more(self):
        return not self.queue.empty()

    def close(self):
        self.closed = True


def feed_from(source, binary, settle=SETTLE):
    return DeviceFeed(source, RUNNER, binary, settle=settle)


@pytest.mark.anyio
async def test_feed_skips_a_short_state(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb())
    source.put([attached("1A2B3C4D", DeviceState.OFFLINE)])
    source.put([attached("1A2B3C4D", model="Pixel_8")])
    assert await feed.next() == [PIXEL]


@pytest.mark.anyio
async def test_feed_does_not_hold_back_steady_changes(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb())

    async def change_steadily():
        for _ in range(30):
            source.put([attached("1A2B3C4D", DeviceState.OFFLINE)])
            await asyncio.sleep(SETTLE / 10)

    changes = asyncio.create_task(change_steadily())
    try:
        start = asyncio.get_running_loop().time()
        assert await feed.next() == [Device("1A2B3C4D", "1A2B3C4D", DeviceState.OFFLINE)]
        assert asyncio.get_running_loop().time() - start < SETTLE * 3
    finally:
        changes.cancel()


@pytest.mark.anyio
async def test_feed_does_not_repeat_a_list(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb(), settle=0)
    source.put([attached("5E6F", DeviceState.UNAUTHORIZED)])
    assert await feed.next() == [Device("5E6F", "5E6F", DeviceState.UNAUTHORIZED)]
    source.put([attached("5E6F", DeviceState.UNAUTHORIZED)])
    source.put([], None)
    assert await feed.next() == []
    assert await feed.next() is None


@pytest.mark.anyio
async def test_feed_sorts_by_serial(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb(), settle=0)
    source.put([attached("B", DeviceState.OFFLINE), attached("A", DeviceState.OFFLINE)])
    assert [device.serial for device in await feed.next()] == ["A", "B"]


@pytest.mark.anyio
async def test_feed_reports_the_last_list_before_the_end(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb())
    source.put([attached("5E6F", DeviceState.OFFLINE)], None)
    assert await feed.next() == [Device("5E6F", "5E6F", DeviceState.OFFLINE)]
    assert await feed.next() is None


@pytest.mark.anyio
async def test_feed_keeps_a_name_while_the_device_stays_ready(fake_adb, spawned):
    source = Source()
    binary = fake_adb(names={"1A2B3C4D": {"output": "Work phone"}})
    feed = feed_from(source, binary, settle=0)
    ready = attached("1A2B3C4D", model="Pixel_8")
    other = attached("5E6F", DeviceState.UNAUTHORIZED)

    def lookups():
        return sum("device_name" in args[0] for args, _kwargs, _process in spawned)

    source.put([ready])
    assert (await feed.next())[0].name == "Work phone"
    source.put([ready, other])
    assert (await feed.next())[0].name == "Work phone"
    assert lookups() == 1

    source.put([attached("1A2B3C4D", DeviceState.OFFLINE, "Pixel_8")])
    assert (await feed.next())[0].name == "Pixel 8"
    source.put([ready])
    assert (await feed.next())[0].name == "Work phone"
    assert lookups() == 2


@pytest.mark.anyio
async def test_feed_reads_the_android_version_once_per_connection(fake_adb, spawned):
    source = Source()
    feed = feed_from(source, fake_adb(androids={"1A2B3C4D": {"output": "30\n11"}}), settle=0)
    ready = attached("1A2B3C4D", model="Pixel_8")
    android = AndroidVersion("11", 30)

    def lookups():
        return sum("ro.build.version.sdk" in args[0] for args, _kwargs, _process in spawned)

    source.put([attached("1A2B3C4D", DeviceState.UNAUTHORIZED)])
    assert (await feed.next())[0].android is None
    assert lookups() == 0
    source.put([ready])
    assert (await feed.next())[0].android == android
    source.put([ready, attached("5E6F", DeviceState.UNAUTHORIZED)])
    assert (await feed.next())[0].android == android
    assert lookups() == 1

    source.put([])
    assert await feed.next() == []
    source.put([ready])
    assert (await feed.next())[0].android == android
    assert lookups() == 2


@pytest.mark.anyio
async def test_feed_asks_again_for_a_name_it_could_not_read(fake_adb, spawned):
    source = Source()
    feed = feed_from(source, fake_adb(), settle=0)
    source.put([attached("1A2B3C4D", model="Pixel_8")])
    assert await feed.next() == [PIXEL]
    source.put([attached("1A2B3C4D", model="Pixel_8"), attached("5E6F", DeviceState.OFFLINE)])
    await feed.next()
    assert sum("device_name" in args[0] for args, _kwargs, _process in spawned) == 2


@pytest.mark.anyio
async def test_feed_reports_the_last_list_before_a_later_error(fake_adb, caplog):
    source = Source()
    feed = feed_from(source, fake_adb(), settle=0)
    source.put([], ToolExecutionError("adb track-devices output could not be parsed"))
    assert await feed.next() == []
    with caplog.at_level(logging.WARNING):
        assert await feed.next() is None
    assert "could not be parsed" in caplog.text
    assert source.closed


@pytest.mark.anyio
async def test_closing_the_feed_ends_it_at_once(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb())
    source.put([])
    assert await feed.next() == []
    waiting = asyncio.create_task(feed.next())
    await asyncio.sleep(0.05)
    feed.close()
    assert await asyncio.wait_for(waiting, 1) is None
    assert source.closed


@pytest.mark.anyio
async def test_closed_feed_reports_no_more_lists(fake_adb):
    source = Source()
    feed = feed_from(source, fake_adb(), settle=0)
    feed.close()
    source.put([])
    assert await feed.next() is None
