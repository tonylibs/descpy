"""Resolve tag-only release versions using only Python's standard library.

Inputs: RELEASE_BUMP (patch/minor/major), RELEASE_VERSION (optional), and
RELEASE_PRERELEASE (true/false). Outputs go to stdout and GITHUB_OUTPUT, if set.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

CORE = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
STABLE_TAG = re.compile("v" + CORE)
VERSION = re.compile(CORE + r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?")


def resolve_version(tags, bump="patch", version="", prerelease=False):
    """Return validated workflow outputs, or raise ValueError before any output."""
    tags = set(tags)
    if not version:
        if bump not in ("patch", "minor", "major"):
            raise ValueError("bump must be patch, minor, or major")
        stable = [
            tuple(map(int, match.groups()))
            for tag in tags
            if (match := STABLE_TAG.fullmatch(tag))
        ]
        if not stable:
            version = "0.1.0"
        else:
            parts = list(max(stable))
            index = {"major": 0, "minor": 1, "patch": 2}[bump]
            parts[index] += 1
            parts[index + 1 :] = [0] * (2 - index)
            version = ".".join(map(str, parts))

    match = VERSION.fullmatch(version)
    if match is None or (
        match[4]
        and any(
            identifier.isdigit() and len(identifier) > 1 and identifier.startswith("0")
            for identifier in match[4].split(".")
        )
    ):
        raise ValueError(
            "version must be MAJOR.MINOR.PATCH with an optional -PRERELEASE suffix; "
            "no leading v, leading numeric zeros, build metadata, or whitespace"
        )
    tag = "v" + version
    if tag in tags:
        raise ValueError(f"tag {tag} already exists")
    return {
        "version": version,
        "tag": tag,
        "build_name": ".".join(match.group(1, 2, 3)),
        "is_prerelease": str(prerelease or match[4] is not None).lower(),
    }


def main():
    try:
        prerelease = os.environ.get("RELEASE_PRERELEASE", "false")
        if prerelease not in ("true", "false"):
            raise ValueError("RELEASE_PRERELEASE must be true or false")
        tags = subprocess.run(
            ["git", "tag", "--list"],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout.splitlines()
        outputs = resolve_version(
            tags,
            bump=os.environ.get("RELEASE_BUMP", "patch"),
            version=os.environ.get("RELEASE_VERSION", ""),
            prerelease=prerelease == "true",
        )
        text = "".join(f"{key}={value}\n" for key, value in outputs.items())
        if output_path := os.environ.get("GITHUB_OUTPUT"):
            with Path(output_path).open("a", encoding="utf-8", newline="\n") as output:
                output.write(text)
        print(text, end="")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
