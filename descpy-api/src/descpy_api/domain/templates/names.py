"""Rules for the name of a template."""

import unicodedata

from descpy_api.domain.errors import TemplateNameTakenError
from descpy_api.domain.templates.entities import DEFAULT_TEMPLATE

MAX_NAME_LENGTH = 40
NAME_TAKEN = "a template with this name already exists"
# Control characters, line and paragraph separators, and halves of a character, which can't
# be stored. Format characters stay: emoji are joined with them.
_REFUSED_CATEGORIES = frozenset({"Cc", "Cs", "Zl", "Zp"})


def clean_name(raw: str) -> str:
    """Return the name without the spaces around it; raises `ValueError` if it isn't valid."""
    name = raw.strip()
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise ValueError(f"a name needs 1 to {MAX_NAME_LENGTH} characters")
    if any(unicodedata.category(character) in _REFUSED_CATEGORIES for character in name):
        raise ValueError("a name can't have control characters or line breaks")
    return name


def name_key(name: str) -> str:
    """Return what two names share if they differ only in case or in how they are encoded."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def refuse_reserved(name: str) -> None:
    """Raise `TemplateNameTakenError` for the name of the built-in template.

    It isn't stored, so the store can't find out.
    """
    if name_key(name) == name_key(DEFAULT_TEMPLATE.name):
        raise TemplateNameTakenError(NAME_TAKEN)
