"""Use-case unit tests for user templates, using an in-memory store."""

from dataclasses import replace

import pytest

from descpy_api.application.templates.create_template import CreateTemplate
from descpy_api.application.templates.delete_template import DeleteTemplate
from descpy_api.application.templates.list_templates import ListTemplates
from descpy_api.application.templates.select_template import SelectTemplate
from descpy_api.application.templates.update_template import UpdateTemplate
from descpy_api.domain.errors import TemplateNameTakenError
from descpy_api.domain.templates.entities import (
    DEFAULT_TEMPLATE,
    AppTemplate,
    TemplateList,
    TemplateSettings,
)

pytestmark = pytest.mark.anyio
QUIET = TemplateSettings(audio=False)


class FakeStore:
    def __init__(self) -> None:
        self.saved = TemplateList((), 0)

    async def load(self) -> TemplateList:
        return self.saved

    async def add(self, name: str, settings: TemplateSettings) -> AppTemplate:
        template = AppTemplate(len(self.saved.templates) + 1, name, settings)
        self.saved = replace(self.saved, templates=(*self.saved.templates, template))
        return template

    async def replace(self, template: AppTemplate) -> None:
        templates = tuple(template if t.id == template.id else t for t in self.saved.templates)
        self.saved = replace(self.saved, templates=templates)

    async def delete(self, template_id: int) -> None:
        templates = tuple(t for t in self.saved.templates if t.id != template_id)
        self.saved = replace(self.saved, templates=templates)

    async def select(self, template_id: int) -> None:
        self.saved = replace(self.saved, selected_id=template_id)


async def test_default_comes_first():
    store = FakeStore()
    assert await ListTemplates(store).execute() == TemplateList((DEFAULT_TEMPLATE,), 0)
    work = await CreateTemplate(store).execute("Work chat", QUIET)
    await SelectTemplate(store).execute(work.id)
    assert await ListTemplates(store).execute() == TemplateList((DEFAULT_TEMPLATE, work), work.id)


async def test_updates_and_deletes():
    store = FakeStore()
    work = await CreateTemplate(store).execute("Work chat", QUIET)
    updated = await UpdateTemplate(store).execute(work.id, "Chat", TemplateSettings())
    assert updated == AppTemplate(work.id, "Chat", TemplateSettings())
    assert store.saved.templates == (updated,)
    await DeleteTemplate(store).execute(work.id)
    assert store.saved.templates == ()


async def test_no_user_template_can_be_called_default():
    store = FakeStore()
    work = await CreateTemplate(store).execute("Work chat", QUIET)
    with pytest.raises(TemplateNameTakenError):
        await CreateTemplate(store).execute("DEFAULT", QUIET)
    with pytest.raises(TemplateNameTakenError):
        await UpdateTemplate(store).execute(work.id, "default", QUIET)
    assert store.saved.templates == (work,)
