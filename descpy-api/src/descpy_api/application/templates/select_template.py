from descpy_api.domain.templates.ports import TemplateStore


class SelectTemplate:
    """Remember which template the user picked."""

    def __init__(self, store: TemplateStore) -> None:
        self._store = store

    async def execute(self, template_id: int) -> None:
        await self._store.select(template_id)
