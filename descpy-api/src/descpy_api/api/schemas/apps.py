from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.api.schemas.templates import TemplateId
from descpy_api.domain.apps.entities import (
    MAX_PACKAGE_LENGTH,
    PACKAGE_PATTERN,
    AppKind,
    DeviceApp,
)
from descpy_api.domain.templates.entities import DEFAULT_TEMPLATE_ID

PackageName = Annotated[str, Field(pattern=PACKAGE_PATTERN, max_length=MAX_PACKAGE_LENGTH)]


class DeviceAppResponse(BaseModel):
    """An app on a device that can be opened."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    package: str
    kind: AppKind
    asleep: bool


class DeviceAppsResponse(BaseModel):
    """The apps of a device, by name, and after them those that are asleep."""

    apps: list[DeviceAppResponse]

    @classmethod
    def of(cls, apps: list[DeviceApp]) -> "DeviceAppsResponse":
        return cls(apps=[DeviceAppResponse.model_validate(app) for app in apps])


class AppIconsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packages: list[PackageName] = Field(min_length=1, max_length=12)


class AppIconsResponse(BaseModel):
    icons: dict[str, str]


class AppRunRequest(BaseModel):
    """The app to open, the device that has it, and the template; without one, it is Default."""

    model_config = ConfigDict(extra="forbid")

    serial: DeviceSerial
    package: PackageName
    template_id: TemplateId = DEFAULT_TEMPLATE_ID
