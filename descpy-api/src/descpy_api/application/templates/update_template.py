from descpy_api.domain.templates.entities import AppTemplate, TemplateSettings
from descpy_api.domain.templates.names import refuse_reserved
from descpy_api.domain.templates.ports import TemplateStore


class UpdateTemplate:
    """Replace the name and every setting of a user template. Open windows don't change."""

    def __init__(self, store: TemplateStore) -> None:
        self._store = store

    async def execute(self, template_id: int, name: str, settings: TemplateSettings) -> AppTemplate:
        refuse_reserved(name)
        template = AppTemplate(template_id, name, settings)
        await self._store.replace(template)
        return template
