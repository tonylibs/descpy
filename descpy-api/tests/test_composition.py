"""Check that importing the sidecar does no work, in a fresh interpreter."""

import json
import subprocess
import sys

import pytest

# Python's audit events report every process, database, and created or changed file.
RECORDER = """
import json, sys

effects = []

def record(event, args):
    if event in ("subprocess.Popen", "sqlite3.connect", "os.mkdir", "os.rename", "os.remove"):
        effects.append([event, str(args[0])])
    elif event == "open" and isinstance(args[1], str) and set(args[1]) & set("wax+"):
        effects.append([event, str(args[0])])

sys.addaudithook(record)
"""


def side_effects(code: str) -> list[list[str]]:
    result = subprocess.run(
        # -B stops Python itself from writing bytecode files.
        [sys.executable, "-B", "-c", f"{RECORDER}\n{code}\nprint(json.dumps(effects))"],
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=60,
    )
    return json.loads(result.stdout)


def test_composing_the_app_does_no_work():
    assert side_effects("from descpy_api.main import app; app.openapi()") == []


def test_sqlite_base_touches_no_storage():
    code = (
        "from pathlib import Path\n"
        "from descpy_api.infrastructure.core.sqlite_base import SqliteBase\n"
        "SqliteBase(Path('x'))"
    )
    assert side_effects(code) == []


@pytest.mark.parametrize(
    ("code", "event"),
    [
        ("import sqlite3; sqlite3.connect(':memory:')", "sqlite3.connect"),
        ("import subprocess; subprocess.run([sys.executable, '-V'])", "subprocess.Popen"),
        ("import os; open(os.devnull, 'w')", "open"),
    ],
)
def test_recorder_notices_work(code, event):
    # The child's own output would mix with the report.
    code = code.replace("'-V']", "'-V'], capture_output=True")
    assert event in [name for name, _target in side_effects(code)]
