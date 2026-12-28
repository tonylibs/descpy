from typing import Protocol

from descpy_api.domain.templates.entities import AppTemplate, TemplateList, TemplateSettings


class TemplateStore(Protocol):
    """Persists user templates. It doesn't know the built-in one, except as the picked one."""

    async def load(self) -> TemplateList:
        """Return the user templates, oldest first, and the id of the picked template."""
        ...

    async def get(self, template_id: int) -> AppTemplate:
        """Return a user template; raises `TemplateNotFoundError`."""
        ...

    async def add(self, name: str, settings: TemplateSettings) -> AppTemplate:
        """Store a new template; raises `TemplateNameTakenError`."""
        ...

    async def replace(self, template: AppTemplate) -> None:
        """Store other values for a template.

        Raises `TemplateNotFoundError` or `TemplateNameTakenError`.
        """
        ...

    async def delete(self, template_id: int) -> None:
        """Delete a template; raises `TemplateNotFoundError`.

        If it was the picked one, the built-in template is picked from then on.
        """
        ...

    async def select(self, template_id: int) -> None:
        """Remember the picked template; raises `TemplateNotFoundError`."""
        ...
