from descpy_api.domain.templates.entities import DEFAULT_TEMPLATE, TemplateList
from descpy_api.domain.templates.ports import TemplateStore


class ListTemplates:
    """Return the built-in template, then the user's, and which one is picked."""

    def __init__(self, store: TemplateStore) -> None:
        self._store = store

    async def execute(self) -> TemplateList:
        saved = await self._store.load()
        return TemplateList((DEFAULT_TEMPLATE, *saved.templates), saved.selected_id)
