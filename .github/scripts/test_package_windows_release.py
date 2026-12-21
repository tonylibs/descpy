"""Run with: python -m unittest discover -s .github/scripts."""

import json
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

from package_windows_release import (
    create_release_archive,
    sha256_file,
    smoke_test_staged_bundle,
    stage_bundle,
)


def _create_fake_flutter_dir(root: Path) -> Path:
    flutter_dir = root / "flutter_release"
    (flutter_dir / "data").mkdir(parents=True)
    (flutter_dir / "descpy_app.exe").write_bytes(b"flutter-exe")
    (flutter_dir / "flutter_windows.dll").write_bytes(b"flutter-dll")
    (flutter_dir / "data" / "icudtl.dat").write_bytes(b"icu")
    return flutter_dir


def _create_fake_sidecar_dir(root: Path) -> Path:
    sidecar_dir = root / "sidecar_dist"
    (sidecar_dir / "_internal").mkdir(parents=True)
    (sidecar_dir / "descpy-api.exe").write_bytes(b"sidecar-exe")
    (sidecar_dir / "_internal" / "python313.dll").write_bytes(b"python-dll")
    return sidecar_dir


def _create_fake_scrcpy_zip(root: Path, version: str = "5.0") -> tuple[Path, dict[str, str]]:
    archive_path = root / f"scrcpy-win64-v{version}.zip"
    prefix = f"scrcpy-win64-v{version}"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(f"{prefix}/scrcpy.exe", b"scrcpy-bin")
        archive.writestr(f"{prefix}/adb.exe", b"adb-bin")
        archive.writestr(f"{prefix}/scrcpy-server", b"server-jar")
        archive.writestr(f"{prefix}/SDL3.dll", b"sdl3-dll")
        archive.writestr(f"{prefix}/LICENSE.txt", "Apache License 2.0\n")
    pin = {
        "version": version,
        "url": f"https://example.invalid/scrcpy-win64-v{version}.zip",
        "sha256": sha256_file(archive_path),
    }
    return archive_path, pin


def _write_fake_sidecar_script(
    root: Path,
    *,
    stage_dir: Path,
    healthy: bool = True,
    scrcpy_version: str = "5.0",
    create_db: bool = True,
    pollute_stage: bool = False,
) -> Path:
    script = root / "fake_sidecar.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import argparse
            import json
            import os
            from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
            from pathlib import Path

            parser = argparse.ArgumentParser()
            parser.add_argument("--host", default="127.0.0.1")
            parser.add_argument("--port", type=int, default=8000)
            args = parser.parse_args()

            assert "DESCPY_TOOLS_MANIFEST" not in os.environ, "manifest env must be unset"
            data_dir = Path(os.environ["DESCPY_DATA_DIR"])
            stage_dir = Path({str(stage_dir)!r})
            manifest = json.loads((stage_dir / "tools" / "tools.json").read_text(encoding="utf-8"))
            scrcpy_path = (stage_dir / "tools" / manifest["scrcpy"]["path"]).resolve()

            class Handler(BaseHTTPRequestHandler):
                protocol_version = "HTTP/1.1"

                def do_GET(self):
                    if self.path == "/health":
                        if {create_db!r}:
                            (data_dir / "descpy.db").write_bytes(b"sqlite")
                        if {pollute_stage!r}:
                            (stage_dir / "stray.txt").write_text("oops", encoding="utf-8")
                        body = json.dumps({{"healthy": {healthy!r}, "reason": None, "hint": None}})
                    elif self.path == "/scrcpy/version":
                        body = json.dumps({{"version": {scrcpy_version!r}, "path": str(scrcpy_path)}})
                    else:
                        self.send_response(404)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    encoded = body.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(encoded)))
                    self.end_headers()
                    self.wfile.write(encoded)

                def log_message(self, format, *args):
                    pass

            ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
            """
        ),
        encoding="utf-8",
    )
    return script


class PackageWindowsReleaseTests(unittest.TestCase):
    def test_stage_smoke_and_archive_happy_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            flutter_dir = _create_fake_flutter_dir(root)
            sidecar_dir = _create_fake_sidecar_dir(root)
            scrcpy_zip, pin = _create_fake_scrcpy_zip(root, version="5.0")
            license_file = root / "LICENSE"
            license_file.write_text("MIT License\n", encoding="utf-8")

            stage_dir = stage_bundle(
                version="0.1.0",
                flutter_release_dir=flutter_dir,
                sidecar_dist_dir=sidecar_dir,
                scrcpy_archive=scrcpy_zip,
                scrcpy_pin=pin,
                license_file=license_file,
                stage_parent=root / "stage",
            )

            self.assertEqual(stage_dir.name, "descpy-windows-x64-v0.1.0")
            self.assertEqual(
                json.loads((stage_dir / "tools" / "tools.json").read_text(encoding="utf-8")),
                {
                    "scrcpy": {"path": "scrcpy/scrcpy.exe"},
                    "adb": {"path": "scrcpy/adb.exe"},
                },
            )
            self.assertTrue((stage_dir / "THIRD_PARTY_NOTICES" / "scrcpy-LICENSE.txt").is_file())
            self.assertTrue((stage_dir / "THIRD_PARTY_NOTICES" / "NOTICE.txt").is_file())

            fake_sidecar = _write_fake_sidecar_script(root, stage_dir=stage_dir)
            smoke_test_staged_bundle(
                stage_dir,
                "5.0",
                sidecar_command=[sys.executable, str(fake_sidecar)],
            )

            archive_path, checksums_path = create_release_archive(stage_dir, root / "out")
            self.assertEqual(archive_path.name, "descpy-windows-x64-v0.1.0.zip")
            self.assertEqual(
                checksums_path.read_text(encoding="utf-8"),
                f"{sha256_file(archive_path)}  descpy-windows-x64-v0.1.0.zip\n",
            )
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
            for expected in (
                "descpy-windows-x64-v0.1.0/descpy_app.exe",
                "descpy-windows-x64-v0.1.0/flutter_windows.dll",
                "descpy-windows-x64-v0.1.0/data/icudtl.dat",
                "descpy-windows-x64-v0.1.0/sidecar/descpy-api.exe",
                "descpy-windows-x64-v0.1.0/sidecar/_internal/python313.dll",
                "descpy-windows-x64-v0.1.0/tools/tools.json",
                "descpy-windows-x64-v0.1.0/tools/scrcpy/scrcpy.exe",
                "descpy-windows-x64-v0.1.0/tools/scrcpy/adb.exe",
                "descpy-windows-x64-v0.1.0/tools/scrcpy/scrcpy-server",
                "descpy-windows-x64-v0.1.0/LICENSE",
                "descpy-windows-x64-v0.1.0/THIRD_PARTY_NOTICES/scrcpy-LICENSE.txt",
                "descpy-windows-x64-v0.1.0/THIRD_PARTY_NOTICES/NOTICE.txt",
            ):
                self.assertIn(expected, names)

    def test_checksum_mismatch_aborts_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            flutter_dir = _create_fake_flutter_dir(root)
            sidecar_dir = _create_fake_sidecar_dir(root)
            scrcpy_zip, pin = _create_fake_scrcpy_zip(root)
            pin["sha256"] = "0" * 64
            license_file = root / "LICENSE"
            license_file.write_text("MIT\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                stage_bundle(
                    version="0.1.0",
                    flutter_release_dir=flutter_dir,
                    sidecar_dist_dir=sidecar_dir,
                    scrcpy_archive=scrcpy_zip,
                    scrcpy_pin=pin,
                    license_file=license_file,
                    stage_parent=root / "stage",
                )
            self.assertFalse((root / "stage").exists())

    def test_smoke_test_fails_when_unhealthy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scrcpy_zip, pin = _create_fake_scrcpy_zip(root)
            license_file = root / "LICENSE"
            license_file.write_text("MIT\n", encoding="utf-8")
            stage_dir = stage_bundle(
                version="0.1.0",
                flutter_release_dir=_create_fake_flutter_dir(root),
                sidecar_dist_dir=_create_fake_sidecar_dir(root),
                scrcpy_archive=scrcpy_zip,
                scrcpy_pin=pin,
                license_file=license_file,
                stage_parent=root / "stage",
            )
            fake_sidecar = _write_fake_sidecar_script(root, stage_dir=stage_dir, healthy=False)
            with self.assertRaisesRegex(RuntimeError, "unhealthy"):
                smoke_test_staged_bundle(
                    stage_dir,
                    "5.0",
                    sidecar_command=[sys.executable, str(fake_sidecar)],
                )

    def test_smoke_test_fails_when_db_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scrcpy_zip, pin = _create_fake_scrcpy_zip(root)
            license_file = root / "LICENSE"
            license_file.write_text("MIT\n", encoding="utf-8")
            stage_dir = stage_bundle(
                version="0.1.0",
                flutter_release_dir=_create_fake_flutter_dir(root),
                sidecar_dist_dir=_create_fake_sidecar_dir(root),
                scrcpy_archive=scrcpy_zip,
                scrcpy_pin=pin,
                license_file=license_file,
                stage_parent=root / "stage",
            )
            fake_sidecar = _write_fake_sidecar_script(root, stage_dir=stage_dir, create_db=False)
            with self.assertRaisesRegex(RuntimeError, "descpy.db"):
                smoke_test_staged_bundle(
                    stage_dir,
                    "5.0",
                    sidecar_command=[sys.executable, str(fake_sidecar)],
                )

    def test_smoke_test_fails_if_stage_dir_is_polluted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scrcpy_zip, pin = _create_fake_scrcpy_zip(root)
            license_file = root / "LICENSE"
            license_file.write_text("MIT\n", encoding="utf-8")
            stage_dir = stage_bundle(
                version="0.1.0",
                flutter_release_dir=_create_fake_flutter_dir(root),
                sidecar_dist_dir=_create_fake_sidecar_dir(root),
                scrcpy_archive=scrcpy_zip,
                scrcpy_pin=pin,
                license_file=license_file,
                stage_parent=root / "stage",
            )
            fake_sidecar = _write_fake_sidecar_script(root, stage_dir=stage_dir, pollute_stage=True)
            with self.assertRaisesRegex(RuntimeError, "modified staged bundle"):
                smoke_test_staged_bundle(
                    stage_dir,
                    "5.0",
                    sidecar_command=[sys.executable, str(fake_sidecar)],
                )


if __name__ == "__main__":
    unittest.main()
