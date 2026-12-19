"""What a feature is: options with named choices that set scrcpy options (see ADR-0008)."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from descpy_api.domain.errors import InvalidChoiceError, UnknownFeatureError
from descpy_api.domain.scrcpy.entities import Display
from descpy_api.domain.scrcpy.options import ScrcpyOptions

# The fields of `ScrcpyOptions` to set, by name.
type Settings = Mapping[str, object]

MAIN_DISPLAY_ID = 0
# As scrcpy reads it: a decimal 32-bit integer.
_DISPLAY_ID = re.compile(r"0|[1-9][0-9]{0,9}")
_MAX_DISPLAY_ID = 2**31 - 1


@dataclass(frozen=True)
class Choice:
    """One value that an option can have. `value` is stored, so don't change it."""

    value: str
    name: str
    settings: Settings = field(default_factory=dict)


@dataclass(frozen=True)
class Option:
    """Something the user can choose. `id` is stored, so don't change it."""

    id: str
    name: str
    choices: tuple[Choice, ...]
    default: str

    @property
    def depends_on_device(self) -> bool:
        """Whether `choices` is incomplete, because the device decides what there is."""
        return False

    def settings_for(self, value: str) -> Settings:
        """Return what a value sets; raises `InvalidChoiceError` if it isn't allowed."""
        for choice in self.choices:
            if choice.value == value:
                return choice.settings
        raise InvalidChoiceError(f"option {self.id} doesn't allow this value")

    def allows(self, value: str) -> bool:
        try:
            self.settings_for(value)
        except InvalidChoiceError:
            return False
        return True


@dataclass(frozen=True)
class ScreenOption(Option):
    """A display of the device, by id. `choices` only has the main screen."""

    choices: tuple[Choice, ...] = (Choice(str(MAIN_DISPLAY_ID), "Main screen"),)
    default: str = str(MAIN_DISPLAY_ID)

    @property
    def depends_on_device(self) -> bool:
        return True

    def settings_for(self, value: str) -> Settings:
        if not _DISPLAY_ID.fullmatch(value) or int(value) > _MAX_DISPLAY_ID:
            raise InvalidChoiceError(f"option {self.id} doesn't allow this value")
        return {"display_id": int(value)}

    def choices_for(self, displays: Iterable[Display]) -> tuple[Choice, ...]:
        """Return the displays of one device as choices, with the main screen first."""
        return tuple(
            Choice(str(display.id), _name_display(display))
            for display in sorted(displays, key=lambda display: display.id)
        )


def _name_display(display: Display) -> str:
    name = "Main screen" if display.id == MAIN_DISPLAY_ID else f"Screen {display.id}"
    return f"{name} ({display.size})" if display.size else name


@dataclass(frozen=True)
class Feature:
    """Something the user can run on a device. `id` is stored, so don't change it."""

    id: str
    name: str
    description: str
    options: tuple[Option, ...]
    # Behavior that isn't an option.
    fixed: Settings = field(default_factory=dict)

    def get_option(self, option_id: str) -> Option:
        for option in self.options:
            if option.id == option_id:
                return option
        raise UnknownFeatureError("unknown option")

    def complete(self, values: Mapping[str, str]) -> dict[str, str]:
        """Check the values and add the default of every option that has none."""
        if values.keys() - {option.id for option in self.options}:
            raise InvalidChoiceError("the feature doesn't have one of the options")
        completed = {option.id: values.get(option.id, option.default) for option in self.options}
        for option in self.options:
            option.settings_for(completed[option.id])
        return completed

    def prefill(self, saved: Mapping[str, str]) -> dict[str, str]:
        """Return the saved values that are still valid, and defaults for the others.

        An option that depends on the device gets its default, as the device is unknown.
        """
        usable = {
            option.id: saved[option.id]
            for option in self.options
            if option.id in saved
            and not option.depends_on_device
            and option.allows(saved[option.id])
        }
        return self.complete(usable)

    def build_options(self, serial: str, values: Mapping[str, str]) -> ScrcpyOptions:
        """Return the scrcpy options that run the feature with these values."""
        completed = self.complete(values)
        chosen = [option.settings_for(completed[option.id]) for option in self.options]
        merged: dict[str, object] = {"serial": serial}
        for settings in (self.fixed, *chosen):
            if repeated := merged.keys() & settings.keys():
                raise ValueError(f"feature {self.id} sets {', '.join(sorted(repeated))} twice")
            merged = {**merged, **settings}
        return ScrcpyOptions.model_validate(merged)


def find_feature(features: Iterable[Feature], feature_id: str) -> Feature:
    for feature in features:
        if feature.id == feature_id:
            return feature
    raise UnknownFeatureError("unknown feature")
