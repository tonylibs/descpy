from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.application.features.list_choices import ListedChoices
from descpy_api.application.features.list_features import ListedFeature

# The serial becomes a process argument, which can't hold a NUL character.
DeviceSerial = Annotated[str, Field(pattern=r"^[^\x00]+$")]


class ChoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    value: str
    name: str


class OptionResponse(BaseModel):
    """An option of a feature. `value` is the one last used, or the default.

    If it `depends_on_device`, ask for its choices on the device: there can be more, and
    the value last used is only given there.
    """

    id: str
    name: str
    choices: list[ChoiceResponse]
    default: str
    value: str
    depends_on_device: bool


class FeatureResponse(BaseModel):
    id: str
    name: str
    description: str
    options: list[OptionResponse]

    @classmethod
    def of(cls, listed: ListedFeature) -> "FeatureResponse":
        feature = listed.feature
        return cls(
            id=feature.id,
            name=feature.name,
            description=feature.description,
            options=[
                OptionResponse(
                    id=option.id,
                    name=option.name,
                    choices=[ChoiceResponse.model_validate(choice) for choice in option.choices],
                    default=option.default,
                    value=listed.values[option.id],
                    depends_on_device=option.depends_on_device,
                )
                for option in feature.options
            ],
        )


class FeaturesResponse(BaseModel):
    """The built-in features, in the order to show them."""

    features: list[FeatureResponse]

    @classmethod
    def of(cls, listed: list[ListedFeature]) -> "FeaturesResponse":
        return cls(features=[FeatureResponse.of(item) for item in listed])


class ChoicesResponse(BaseModel):
    """What an option offers on one device. `value` is the one last used, or the default."""

    choices: list[ChoiceResponse]
    value: str

    @classmethod
    def of(cls, listed: ListedChoices) -> "ChoicesResponse":
        return cls(
            choices=[ChoiceResponse.model_validate(choice) for choice in listed.choices],
            value=listed.value,
        )


class RunRequest(BaseModel):
    """The device, by its serial from `GET /devices`, and values by option id.

    Options that are left out use their default.
    """

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    options: dict[str, str] = {}
