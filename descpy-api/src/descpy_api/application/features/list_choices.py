from collections.abc import Sequence
from dataclasses import dataclass

from descpy_api.domain.features.entities import Choice, Feature, ScreenOption, find_feature
from descpy_api.domain.features.ports import ChoiceStore
from descpy_api.domain.scrcpy.ports import DisplayLister


@dataclass(frozen=True)
class ListedChoices:
    """The choices of an option on one device, and the value to fill in."""

    choices: tuple[Choice, ...]
    value: str


class ListChoices:
    """List what an option offers on a device."""

    def __init__(
        self, features: Sequence[Feature], store: ChoiceStore, displays: DisplayLister
    ) -> None:
        self._features = features
        self._store = store
        self._displays = displays

    async def execute(self, feature_id: str, option_id: str, serial: str) -> ListedChoices:
        option = find_feature(self._features, feature_id).get_option(option_id)
        saved = (await self._store.load(feature_id)).get(option_id)
        choices = option.choices
        if isinstance(option, ScreenOption):
            choices = option.choices_for(await self._displays.list_displays(serial))
        is_offered = any(choice.value == saved for choice in choices)
        return ListedChoices(choices, saved if saved and is_offered else option.default)
