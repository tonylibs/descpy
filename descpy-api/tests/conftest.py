import os

import pytest


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def fake_executable(tmp_path):
    """Build a real, device-free executable for subprocess and HTTP tests."""
    counter = 0

    def make(output="scrcpy 5.0", exit_code=0, sleep=False):
        nonlocal counter
        counter += 1
        path = tmp_path / f"fake-{counter}{'.cmd' if os.name == 'nt' else ''}"
        if os.name == "nt":
            lines = ["@echo off"]
            if sleep:
                lines.append("ping -n 3 127.0.0.1 >nul")
            lines.extend(f"echo({line}" for line in output.splitlines())
            lines.append(f"exit /b {exit_code}")
        else:
            lines = ["#!/bin/sh"]
            if sleep:
                lines.append("sleep 2")
            lines.extend(
                "printf '%s\\n' '" + line.replace("'", "'\"'\"'") + "'"
                for line in output.splitlines()
            )
            lines.append(f"exit {exit_code}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    return make
