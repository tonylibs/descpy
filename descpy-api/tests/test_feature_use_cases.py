"""The use cases for features, without HTTP, processes or a database."""

import logging

import pytest

from descpy_api.application.features.list_choices import ListChoices
from descpy_api.application.features.list_features import ListFeatures
from descpy_api.application.features.run_feature import RunFeature
from descpy_api.domain.errors import (
    InvalidChoiceError,
    StorageError,
    ToolUnavailableError,
    UnknownFeatureError,
)
from descpy_api.domain.features.catalogue import DEX, FEATURES, MIRROR
from descpy_api.domain.features.entities import Choice, Feature, Option
from descpy_api.domain.scrcpy.entities import Display

pytestmark = pytest.mark.anyio

SERIAL = "1A2B3C4D"
MAIN = Display(0, "1080x2400")
RECORDER = Feature(
    id="recorder",
    name="Recorder",
    description="Made up for this test.",
    options=(
        Option("format", "Format", (Choice("mp4", "MP4"), Choice("mkv", "MKV")), default="mp4"),
    ),
    fixed={"no_window": True},
)


class Store:
    """Saved choices in memory. `events` records the order of what happened."""

    def __init__(self, saved=None, *, events=None, error=None):
        self.saved = saved or {}
        self.events = events if events is not None else []
        self.error = error

    async def load(self, feature_id):
        return dict(self.saved.get(feature_id, {}))

    async def save(self, feature_id, values):
        self.events.append("save")
        if self.error:
            raise self.error
        self.saved = {**self.saved, feature_id: dict(values)}


class Scrcpy:
    """Displays and launches in memory."""

    def __init__(self, displays=(MAIN,), *, events=None, error=None):
        self.displays = displays
        self.events = events if events is not None else []
        self.error = error
        self.asked = []
        self.launched = []

    async def list_displays(self, serial):
        self.asked.append(serial)
        return list(self.displays)

    async def launch(self, options):
        self.events.append("launch")
        if self.error:
            raise self.error
        self.launched.append(options)


# Listing features


async def test_lists_features_with_defaults():
    listed = await ListFeatures(FEATURES, Store()).execute()
    assert [item.feature for item in listed] == [MIRROR, DEX]
    assert [item.values for item in listed] == [MIRROR.complete({}), DEX.complete({})]


async def test_lists_features_with_saved_values():
    store = Store({"mirror": {"quality": "low", "audio": "gone", "screen": "2", "old": "x"}})
    [mirror, dex] = await ListFeatures(FEATURES, store).execute()
    # The device that has display 2 may not be attached, so it is not filled in here.
    assert mirror.values == MIRROR.complete({"quality": "low"})
    assert dex.values == DEX.complete({})


# Choices for a device


async def test_screens_come_from_the_device():
    scrcpy = Scrcpy([Display(7, None), Display(2, "1280x720"), MAIN])
    result = await ListChoices(FEATURES, Store(), scrcpy).execute("mirror", "screen", SERIAL)
    assert [(choice.value, choice.name) for choice in result.choices] == [
        ("0", "Main screen (1080x2400)"),
        ("2", "Screen 2 (1280x720)"),
        ("7", "Screen 7"),
    ]
    assert result.value == "0"
    assert scrcpy.asked == [SERIAL]


@pytest.mark.parametrize(
    ("displays", "expected"),
    [([MAIN, Display(2, "1280x720")], "2"), ([MAIN], "0")],
    ids=["still-there", "gone"],
)
async def test_fills_in_the_saved_screen_only_if_the_device_has_it(displays, expected):
    store = Store({"mirror": {"screen": "2"}})
    result = await ListChoices(FEATURES, store, Scrcpy(displays)).execute(
        "mirror", "screen", SERIAL
    )
    assert result.value == expected


async def test_other_choices_do_not_contact_the_device():
    scrcpy = Scrcpy()
    store = Store({"mirror": {"quality": "low"}})
    result = await ListChoices(FEATURES, store, scrcpy).execute("mirror", "quality", SERIAL)
    assert [choice.value for choice in result.choices] == ["best", "balanced", "low"]
    assert result.value == "low"
    assert scrcpy.asked == []


@pytest.mark.parametrize(("feature", "option"), [("x", "screen"), ("mirror", "x")])
async def test_choices_of_something_unknown(feature, option):
    with pytest.raises(UnknownFeatureError):
        await ListChoices(FEATURES, Store(), Scrcpy()).execute(feature, option, SERIAL)


# Running


async def test_run_launches_and_then_saves_every_value():
    events = []
    store, scrcpy = Store(events=events), Scrcpy(events=events)
    await RunFeature(FEATURES, scrcpy, store).execute("mirror", SERIAL, {"audio": "off"})
    assert events == ["launch", "save"]
    assert scrcpy.launched == [MIRROR.build_options(SERIAL, {"audio": "off"})]
    assert store.saved == {"mirror": MIRROR.complete({"audio": "off"})}


async def test_run_uses_defaults_and_not_saved_values_for_left_out_options():
    scrcpy = Scrcpy()
    store = Store({"mirror": {"audio": "off"}})
    await RunFeature(FEATURES, scrcpy, store).execute("mirror", SERIAL, {})
    assert scrcpy.launched == [MIRROR.build_options(SERIAL, {})]


async def test_failed_launch_saves_nothing():
    store = Store({"mirror": {"audio": "off"}})
    scrcpy = Scrcpy(error=ToolUnavailableError("scrcpy unavailable"))
    with pytest.raises(ToolUnavailableError):
        await RunFeature(FEATURES, scrcpy, store).execute("mirror", SERIAL, {"audio": "on"})
    assert store.saved == {"mirror": {"audio": "off"}}
    assert store.events == []


async def test_failed_save_is_only_logged(caplog):
    scrcpy = Scrcpy()
    store = Store(error=StorageError("storage could not be used"))
    await RunFeature(FEATURES, scrcpy, store).execute("dex", SERIAL, {})
    assert len(scrcpy.launched) == 1
    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert record.exc_info is not None


@pytest.mark.parametrize(
    ("feature", "values", "error"),
    [
        ("x", {}, UnknownFeatureError),
        ("mirror", {"audio": "loud"}, InvalidChoiceError),
        ("mirror", {"resolution": "1280x720"}, InvalidChoiceError),
    ],
)
async def test_invalid_run_starts_and_saves_nothing(feature, values, error):
    events = []
    run = RunFeature(FEATURES, Scrcpy(events=events), Store(events=events))
    with pytest.raises(error):
        await run.execute(feature, SERIAL, values)
    assert events == []


# Adding a feature


async def test_a_new_feature_needs_nothing_but_its_definition():
    store, scrcpy = Store(), Scrcpy()
    await RunFeature((RECORDER,), scrcpy, store).execute("recorder", SERIAL, {"format": "mkv"})
    assert scrcpy.launched[0].no_window
    [listed] = await ListFeatures((RECORDER,), store).execute()
    assert listed.values == {"format": "mkv"}
