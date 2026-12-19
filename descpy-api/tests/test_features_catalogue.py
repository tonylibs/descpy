"""The features themselves: what each choice means for scrcpy."""

import itertools

import pytest

from descpy_api.domain.errors import InvalidChoiceError
from descpy_api.domain.features.catalogue import DEX, FEATURES, MIRROR
from descpy_api.domain.features.entities import Choice, Feature, Option, ScreenOption
from descpy_api.domain.scrcpy.options import ScrcpyOptions
from descpy_api.infrastructure.scrcpy.command import build_scrcpy_args

SERIAL = "1A2B3C4D"
MIRROR_DEFAULTS = {
    "--display-id=0",
    "--max-fps=60.0",
    "--max-size=1600",
    "--stay-awake",
    "--video-bit-rate=8M",
}
DEX_DEFAULTS = {
    "--display-ime-policy=fallback",
    "--new-display=1920x1080/160",
    "--no-vd-destroy-content",
}


def flags(feature: Feature, **values: str) -> set[str]:
    """Return the scrcpy arguments without the serial, which is always there."""
    chosen = {option.replace("_", "-"): value for option, value in values.items()}
    args = build_scrcpy_args(feature.build_options(SERIAL, chosen))
    assert f"--serial={SERIAL}" in args
    return set(args) - {f"--serial={SERIAL}"}


def combinations(feature: Feature):
    """Yield every combination of values of a feature."""
    ids = [option.id for option in feature.options]
    values = [[choice.value for choice in option.choices] for option in feature.options]
    for combination in itertools.product(*values):
        yield dict(zip(ids, combination, strict=True))


def test_lists_mirror_and_then_dex():
    assert [(feature.id, feature.name) for feature in FEATURES] == [
        ("mirror", "Mirror"),
        ("dex", "Dex"),
    ]
    assert [option.id for option in MIRROR.options] == [
        "screen",
        "quality",
        "audio",
        "phone-screen",
        "window",
    ]
    assert [option.id for option in DEX.options] == ["resolution", "on-close", "audio", "window"]


@pytest.mark.parametrize("feature", FEATURES, ids=lambda feature: feature.id)
def test_ids_are_unique_and_defaults_are_choices(feature):
    option_ids = [option.id for option in feature.options]
    assert len(set(option_ids)) == len(option_ids)
    for option in feature.options:
        values = [choice.value for choice in option.choices]
        assert len(set(values)) == len(values)
        assert option.default in values


@pytest.mark.parametrize("feature", FEATURES, ids=lambda feature: feature.id)
def test_every_combination_builds_valid_options(feature):
    for values in combinations(feature):
        options = feature.build_options(SERIAL, values)
        assert isinstance(options, ScrcpyOptions)
        assert options.serial == SERIAL
        # The user always has control, and Dex is a whole desktop.
        assert not options.no_control
        assert options.start_app is None
        assert not options.no_vd_system_decorations
        assert options.display_ime_policy == ("fallback" if feature is DEX else None)


def test_mirror_defaults():
    assert flags(MIRROR) == MIRROR_DEFAULTS


def test_dex_defaults():
    assert flags(DEX) == DEX_DEFAULTS


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"screen": "2"}, MIRROR_DEFAULTS - {"--display-id=0"} | {"--display-id=2"}),
        ({"quality": "best"}, {"--display-id=0", "--stay-awake", "--video-bit-rate=16M"}),
        (
            {"quality": "low"},
            {
                "--display-id=0",
                "--stay-awake",
                "--max-size=1024",
                "--video-bit-rate=2M",
                "--max-fps=30.0",
            },
        ),
        ({"audio": "on"}, MIRROR_DEFAULTS),
        ({"audio": "off"}, MIRROR_DEFAULTS | {"--no-audio"}),
        ({"phone_screen": "off"}, MIRROR_DEFAULTS | {"--turn-screen-off"}),
        ({"window": "on-top"}, MIRROR_DEFAULTS | {"--always-on-top"}),
        ({"window": "fullscreen"}, MIRROR_DEFAULTS | {"--fullscreen"}),
    ],
)
def test_mirror_choices(values, expected):
    assert flags(MIRROR, **values) == expected


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (
            {"resolution": "1280x720"},
            DEX_DEFAULTS - {"--new-display=1920x1080/160"} | {"--new-display=1280x720/160"},
        ),
        (
            {"resolution": "2560x1440"},
            DEX_DEFAULTS - {"--new-display=1920x1080/160"} | {"--new-display=2560x1440/213"},
        ),
        ({"on_close": "close"}, DEX_DEFAULTS - {"--no-vd-destroy-content"}),
        (
            {"audio": "off", "window": "fullscreen"},
            DEX_DEFAULTS | {"--no-audio", "--fullscreen"},
        ),
    ],
)
def test_dex_choices(values, expected):
    assert flags(DEX, **values) == expected


def test_fills_in_the_defaults():
    values = MIRROR.complete({"audio": "off"})
    assert values == {
        "screen": "0",
        "quality": "balanced",
        "audio": "off",
        "phone-screen": "on",
        "window": "normal",
    }


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"secret": "x"}, "the feature doesn't have one of the options"),
        ({"quality": "secret"}, "option quality doesn't allow this value"),
        ({"screen": ""}, "option screen doesn't allow this value"),
        ({"screen": "-1"}, "option screen doesn't allow this value"),
        ({"screen": "01"}, "option screen doesn't allow this value"),
        ({"screen": "٢"}, "option screen doesn't allow this value"),
        ({"screen": "2 --record=x.mp4"}, "option screen doesn't allow this value"),
        ({"screen": "2\n"}, "option screen doesn't allow this value"),
        ({"screen": "2147483648"}, "option screen doesn't allow this value"),
        ({"screen": "9" * 5000}, "option screen doesn't allow this value"),
    ],
)
def test_rejects_what_the_feature_does_not_offer(values, message):
    with pytest.raises(InvalidChoiceError) as error:
        MIRROR.complete(values)
    assert str(error.value) == message


def test_prefills_saved_values_and_ignores_outdated_ones():
    saved = {"audio": "off", "quality": "gone", "old-option": "x"}
    assert MIRROR.prefill(saved) == MIRROR.complete({"audio": "off"})


def test_does_not_prefill_a_screen_without_knowing_the_device():
    assert MIRROR.prefill({"screen": "2"})["screen"] == "0"


def test_two_choices_must_not_set_the_same_scrcpy_option():
    def option(name: str, size: int) -> Option:
        return Option(name, name, (Choice("x", "X", {"max_size": size}),), "x")

    feature = Feature("f", "F", "", (option("a", 1), option("b", 2)))
    with pytest.raises(ValueError, match="max_size"):
        feature.build_options(SERIAL, {})


def test_screen_option_depends_on_the_device():
    dependent = [o.id for f in FEATURES for o in f.options if o.depends_on_device]
    assert dependent == ["screen"]
    assert isinstance(MIRROR.options[0], ScreenOption)
