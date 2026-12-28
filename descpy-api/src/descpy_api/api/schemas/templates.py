from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE_ID,
    AppTemplate,
    Keyboard,
    OnClose,
    OnOpen,
    StartingSize,
    TemplateList,
    TemplateQuality,
    TemplateSettings,
)
from descpy_api.domain.templates.names import clean_name

# SQLite can't look for a larger number.
MAX_TEMPLATE_ID = 2**63 - 1

TemplateId = Annotated[int, Field(strict=True, ge=DEFAULT_TEMPLATE_ID, le=MAX_TEMPLATE_ID)]
TemplateName = Annotated[
    str,
    AfterValidator(clean_name),
    Field(description="1 to 40 characters, without the spaces around it"),
]
StrictBool = Annotated[bool, Field(strict=True)]


class TemplateResponse(BaseModel):
    """A template and its choices."""

    id: int
    name: str
    built_in: bool
    starting_size: StartingSize
    on_close: OnClose
    on_open: OnOpen
    keyboard: Keyboard
    audio: bool
    quality: TemplateQuality

    @classmethod
    def of(cls, template: AppTemplate) -> "TemplateResponse":
        settings = template.settings
        return cls(
            id=template.id,
            name=template.name,
            built_in=template.is_built_in,
            starting_size=settings.starting_size,
            on_close=settings.on_close,
            on_open=settings.on_open,
            keyboard=settings.keyboard,
            audio=settings.audio,
            quality=settings.quality,
        )


class TemplatesResponse(BaseModel):
    """The built-in template, then the user's, oldest first, and the id of the picked one."""

    templates: list[TemplateResponse]
    selected_id: int

    @classmethod
    def of(cls, listed: TemplateList) -> "TemplatesResponse":
        return cls(
            templates=[TemplateResponse.of(template) for template in listed.templates],
            selected_id=listed.selected_id,
        )


class TemplateUpdateRequest(BaseModel):
    """The new name and settings of a template. None can be left out."""

    model_config = ConfigDict(extra="forbid")

    name: TemplateName
    starting_size: StartingSize
    on_close: OnClose
    on_open: OnOpen
    keyboard: Keyboard
    audio: StrictBool
    quality: TemplateQuality

    def to_settings(self) -> TemplateSettings:
        return TemplateSettings(
            starting_size=self.starting_size,
            on_close=self.on_close,
            on_open=self.on_open,
            keyboard=self.keyboard,
            audio=self.audio,
            quality=self.quality,
        )


class TemplateCreateRequest(TemplateUpdateRequest):
    """A new template. Omitted settings are those of Default."""

    starting_size: StartingSize = StartingSize.PHONE
    on_close: OnClose = OnClose.CLOSE
    on_open: OnOpen = OnOpen.RESUME
    keyboard: Keyboard = Keyboard.PHONE
    audio: StrictBool = True
    quality: TemplateQuality = TemplateQuality.BEST


class TemplateSelectionRequest(BaseModel):
    """The template to pick; 0 is Default."""

    model_config = ConfigDict(extra="forbid")

    id: TemplateId
