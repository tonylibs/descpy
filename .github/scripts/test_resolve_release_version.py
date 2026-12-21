"""Run with: python -m unittest discover -s .github/scripts."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from resolve_release_version import resolve_version


class ResolveVersionTests(unittest.TestCase):
    def test_first_release(self):
        for bump in ("patch", "minor", "major"):
            with self.subTest(bump=bump):
                self.assertEqual(
                    resolve_version([], bump=bump),
                    {
                        "version": "0.1.0",
                        "tag": "v0.1.0",
                        "build_name": "0.1.0",
                        "is_prerelease": "false",
                    },
                )

    def test_bumps_highest_numeric_stable_tag(self):
        tags = ["v0.10.2", "v0.9.0", "v0.10.0", "v0.2.99"]
        for bump, expected in (
            ("patch", "0.10.3"),
            ("minor", "0.11.0"),
            ("major", "1.0.0"),
        ):
            with self.subTest(bump=bump):
                self.assertEqual(resolve_version(tags, bump=bump)["version"], expected)

    def test_ignores_prerelease_and_non_version_tags(self):
        ignored = [
            "v99.0.0-rc.1",
            "release",
            "1.2.3",
            "v01.2.3",
            "v1.2",
            "v1.2.3+build",
            "v١.2.3",
            "v1.2.3\n",
        ]
        self.assertEqual(resolve_version(ignored)["version"], "0.1.0")
        self.assertEqual(resolve_version([*ignored, "v0.1.2"])["version"], "0.1.3")

    def test_explicit_versions_override_bump(self):
        for version in (
            "1.2.3",
            "0.0.0",
            "2.0.0-rc.1",
            "1.2.3-0",
            "1.2.3-alpha-01.a1",
            "1.2.3--",
        ):
            with self.subTest(version=version):
                result = resolve_version(["v9.0.0"], bump="major", version=version)
                self.assertEqual(result["version"], version)
                self.assertEqual(result["tag"], "v" + version)
                self.assertEqual(result["build_name"], version.split("-", 1)[0])
                self.assertEqual(result["is_prerelease"], str("-" in version).lower())

    def test_invalid_versions(self):
        for version in (
            "v1.2.3",
            "1.2",
            "01.2.3",
            "1.02.3",
            "1.2.03",
            "1.2.3+build",
            " 1.2.3",
            "1.2.3 ",
            "1.2.3\n",
            " ",
            "1.2.3-",
            "1.2.3-01",
            "1.2.3-rc.01",
            "1.2.3-a..b",
            "1.2.3-a_b",
            "١.2.3",
            "1.2.3-β",
        ):
            with self.subTest(version=version):
                with self.assertRaisesRegex(ValueError, "version"):
                    resolve_version([], version=version)

    def test_rejects_duplicate_stable_and_prerelease_tags(self):
        for version in ("0.1.0", "0.2.0-rc.1"):
            with self.subTest(version=version):
                with self.assertRaisesRegex(ValueError, "already exists"):
                    resolve_version(["v" + version], version=version)

    def test_explicit_prerelease_flag(self):
        self.assertEqual(resolve_version([], prerelease=True)["is_prerelease"], "true")
        self.assertEqual(
            resolve_version([], version="1.2.3-rc.1")["is_prerelease"], "true"
        )

    def test_invalid_bump(self):
        with self.assertRaisesRegex(ValueError, "bump"):
            resolve_version([], bump="invalid")


class CommandTests(unittest.TestCase):
    def test_reads_git_tags_and_writes_github_output(self):
        script = Path(__file__).with_name("resolve_release_version.py").resolve()
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(["git", "init", "--quiet", directory], check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.com",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "--allow-empty",
                    "--quiet",
                    "-m",
                    "test",
                ],
                cwd=directory,
                check=True,
            )
            subprocess.run(["git", "tag", "v0.10.2"], cwd=directory, check=True)
            output = Path(directory) / "output"
            env = {
                **os.environ,
                "RELEASE_BUMP": "minor",
                "RELEASE_VERSION": "",
                "RELEASE_PRERELEASE": "true",
                "GITHUB_OUTPUT": str(output),
            }
            result = subprocess.run(
                [sys.executable, str(script)],
                cwd=directory,
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            expected = (
                "version=0.11.0\ntag=v0.11.0\nbuild_name=0.11.0\nis_prerelease=true\n"
            )
            self.assertEqual(result.stdout, expected)
            self.assertEqual(output.read_text(encoding="utf-8"), expected)
            for version in ("v1.2.3", "0.10.2"):
                with self.subTest(version=version):
                    output.unlink(missing_ok=True)
                    result = subprocess.run(
                        [sys.executable, str(script)],
                        cwd=directory,
                        env={**env, "RELEASE_VERSION": version},
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Error:", result.stderr)
                    self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
