"""Check that imports between the layers point inward (see ADR-0006)."""

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

import descpy_api

PACKAGE = "descpy_api"
SOURCE = Path(descpy_api.__file__).parent
LAYERS = ("domain", "application", "infrastructure", "api")
# The documented Python imports. They are for outside callers only.
FACADES = ("sdk", "tools")
# Only infrastructure may know how data is stored (see ADR-0007).
STORAGE_MODULES = ("alembic", "sqlalchemy", "sqlite3")
# Standard library modules that start processes or open databases.
OUTWARD_MODULES = (
    "asyncio.subprocess",
    "dbm",
    "multiprocessing",
    "shelve",
    "sqlite3",
    "subprocess",
)


def is_in(module: str, *packages: str) -> bool:
    return any(module == package or module.startswith(f"{package}.") for package in packages)


def is_allowed(layer: str, module: str) -> bool:
    """Whether a module of `layer` may import `module`, which may name an object in one."""
    if is_in(module, *(f"{PACKAGE}.{facade}" for facade in FACADES)):
        return False
    match layer:
        case "domain":
            return is_in(module, f"{PACKAGE}.domain", "pydantic") or is_inner_stdlib(module)
        case "application":
            own = (f"{PACKAGE}.application", f"{PACKAGE}.domain")
            return is_in(module, *own) or is_inner_stdlib(module)
        case "infrastructure":
            own = (f"{PACKAGE}.infrastructure", f"{PACKAGE}.domain")
            return is_in(module, *own) or not is_in(module, PACKAGE)
        case _:
            return not is_in(module, *STORAGE_MODULES)


def is_inner_stdlib(module: str) -> bool:
    return module.split(".")[0] in sys.stdlib_module_names and not is_in(module, *OUTWARD_MODULES)


def imported_modules(tree: ast.AST, package: str) -> Iterator[str]:
    """Yield the absolute name of everything that is imported in a module of `package`."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            parents = package.split(".")
            base = parents[: len(parents) - node.level + 1] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            # `from package import name` can import a module, so the name counts too.
            yield from (f"{module}.{alias.name}" for alias in node.names)


def find_violations(source: Path) -> list[str]:
    """Return "<file> imports <module>" for every import that breaks a layer rule."""
    violations = []
    for path in sorted(source.rglob("*.py")):
        relative = path.relative_to(source)
        if relative.parts[0] in FACADES:
            continue
        layer = relative.parts[0] if len(relative.parts) > 1 else ""
        package = ".".join([PACKAGE, *relative.parent.parts])
        tree = ast.parse(path.read_text(encoding="utf-8"))
        violations += [
            f"{relative.as_posix()} imports {module}"
            for module in dict.fromkeys(imported_modules(tree, package))
            if not is_allowed(layer, module)
        ]
    return violations


@pytest.mark.parametrize("layer", LAYERS)
def test_layer_exists(layer):
    assert (SOURCE / layer / "__init__.py").is_file()


def test_imports_point_inward():
    assert find_violations(SOURCE) == []


@pytest.mark.parametrize(
    ("file", "code", "imported"),
    [
        ("domain/a.py", "import fastapi", "fastapi"),
        ("domain/a.py", "from fastapi import status", "fastapi"),
        ("domain/a.py", "from pydantic_settings import BaseSettings", "pydantic_settings"),
        ("domain/a.py", "import subprocess", "subprocess"),
        ("domain/a.py", "from asyncio import subprocess", "asyncio.subprocess"),
        ("domain/a.py", "import shelve", "shelve"),
        ("domain/a.py", "def f():\n    import sqlite3", "sqlite3"),
        ("domain/a.py", "from descpy_api.config import x", "descpy_api.config.x"),
        ("domain/__init__.py", "from descpy_api import api", "descpy_api.api"),
        ("domain/b/a.py", "from ...application import x", "descpy_api.application.x"),
        ("application/a.py", "from fastapi import status", "fastapi"),
        ("application/a.py", "import pydantic", "pydantic"),
        ("application/a.py", "import subprocess", "subprocess"),
        ("application/b/a.py", "from ...infrastructure import x", "descpy_api.infrastructure.x"),
        ("application/b/__init__.py", "from ... import api", "descpy_api.api"),
        ("infrastructure/a.py", "from descpy_api.api.deps import x", "descpy_api.api.deps.x"),
        ("infrastructure/a.py", "from ..application import x", "descpy_api.application.x"),
        ("infrastructure/a.py", "from descpy_api import main", "descpy_api.main"),
        ("infrastructure/a.py", "from descpy_api.config import x", "descpy_api.config.x"),
        ("api/a.py", "from descpy_api.tools import scrcpy_options", "descpy_api.tools"),
        ("main.py", "from descpy_api.tools.scrcpy_command import x", "descpy_api.tools"),
        ("domain/a.py", "from descpy_api.sdk import Profiler", "descpy_api.sdk.Profiler"),
        ("domain/b/a.py", "from ...sdk import Profiler", "descpy_api.sdk.Profiler"),
        ("application/a.py", "from descpy_api import sdk", "descpy_api.sdk"),
        ("infrastructure/a.py", "import descpy_api.sdk", "descpy_api.sdk"),
        ("api/a.py", "from descpy_api.sdk import Profiler", "descpy_api.sdk.Profiler"),
        ("main.py", "from descpy_api.sdk import Profiler", "descpy_api.sdk.Profiler"),
        ("domain/a.py", "import sqlalchemy", "sqlalchemy"),
        ("application/a.py", "from sqlalchemy.orm import Session", "sqlalchemy.orm"),
        ("api/a.py", "from sqlalchemy.exc import DBAPIError", "sqlalchemy.exc"),
        ("api/a.py", "import sqlite3", "sqlite3"),
        ("config.py", "import sqlite3", "sqlite3"),
        ("main.py", "from alembic import command", "alembic"),
    ],
)
def test_checker_reports_a_forbidden_import(tmp_path, file, code, imported):
    path = tmp_path / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code)
    [violation] = find_violations(tmp_path)
    assert violation.startswith(f"{file} imports {imported}")


@pytest.mark.parametrize(
    ("file", "code"),
    [
        ("domain/a.py", "from pathlib import Path\nfrom pydantic.fields import FieldInfo"),
        ("domain/b/a.py", "from ..errors import x\nfrom . import entities"),
        ("application/a.py", "import asyncio\nfrom descpy_api.domain.errors import x"),
        ("infrastructure/a.py", "import subprocess\nfrom descpy_api.domain.errors import x"),
        ("infrastructure/a.py", "import sqlite3\nfrom sqlalchemy.orm import Session"),
        ("api/a.py", "import fastapi\nfrom descpy_api.infrastructure.core import x"),
        ("tools/a.py", "from descpy_api.domain.scrcpy.options import x"),
        (
            "sdk/__init__.py",
            "from descpy_api.domain.scrcpy.profiler import x\n"
            "from descpy_api.infrastructure.scrcpy.command import y",
        ),
        ("main.py", "from descpy_api.api.errors import x"),
    ],
)
def test_checker_accepts_an_allowed_import(tmp_path, file, code):
    path = tmp_path / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code)
    assert find_violations(tmp_path) == []
