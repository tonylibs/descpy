from descpy_api.domain.templates.entities import AppTemplate, TemplateSettings
from descpy_api.domain.templates.names import refuse_reserved
from descpy_api.domain.templates.ports import TemplateStore


class CreateTemplate:
    """Store a new user template under a name that no other template has."""

    def __init__(self, store: TemplateStore) -> None:
        self._store = store

    async def execute(self, name: str, settings: TemplateSettings) -> AppTemplate:
        refuse_reserved(name)
        return await self._store.add(name, settings)
