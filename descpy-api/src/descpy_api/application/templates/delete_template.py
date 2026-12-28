from descpy_api.domain.templates.ports import TemplateStore


class DeleteTemplate:
    """Delete a user template. If it was picked, the built-in one is from then on."""

    def __init__(self, store: TemplateStore) -> None:
        self._store = store

    async def execute(self, template_id: int) -> None:
        await self._store.delete(template_id)
