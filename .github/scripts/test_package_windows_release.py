"""Run with: python -m unittest discover -s .github/scripts."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

from package_windows_release import (
    create_release_archive,
    sha256_file,
    smoke_test_staged_app,
    smoke_test_staged_bundle,
    stage_bundle,
)


VC_RUNTIME_FILES = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")


def _create_fake_flutter_dir(root: Path) -> Path:
    flutter_dir = root / "flutter_release"
    (flutter_dir / "data").mkdir(parents=True)
    (flutter_dir / "descpy_app.exe").write_bytes(b"flutter-exe")
    (flutter_dir / "flutter_windows.dll").write_bytes(b"flutter-dll")
    for name in VC_RUNTIME_FILES:
        (flutter_dir / name).write_bytes(b"vc-runtime-dll")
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


# Stands in for the app and, with a port as argument, for its service. The service notices
# through its standard input when the app is gone, unless it is meant to stay.
_FAKE_APP = """
import http.server, json, os, pathlib, socket, subprocess, sys, threading

MODE = {mode!r}

def serve(port):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            healthy = MODE != "unhealthy"
            body = json.dumps({{"healthy": healthy}} if self.path == "/health" else []).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    def leave_with_app():
        sys.stdin.read()
        if MODE != "stays":
            os._exit(0)

    threading.Thread(target=leave_with_app, daemon=True).start()
    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    print("listening", flush=True)
    server.serve_forever()

def run_app():
    logs = pathlib.Path(os.environ["DESCPY_DATA_DIR"]) / "logs"
    logs.mkdir(parents=True)
    log = logs / "sidecar.log"
    if MODE == "exits":
        sys.exit(0)
    if MODE == "never starts":
        log.write_text("the reason in the log\\n")
        threading.Event().wait()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    service = subprocess.Popen(
        [sys._base_executable, __file__, str(port)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    service.stdout.readline()
    pathlib.Path({pid_file!r}).write_text(str(service.pid))
    log.write_text(f"started as process {{service.pid}}\\nready on port {{port}}\\n")
    threading.Event().wait()

serve(int(sys.argv[1])) if len(sys.argv) > 1 else run_app()
"""


class SmokeTestStagedAppTests(unittest.TestCase):
    def _smoke_test(self, mode: str, *, startup_timeout: float = 20.0) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            stage_dir = root / "stage"
            stage_dir.mkdir()
            script = root / "fake_app.py"
            self.pid_file = root / "service.pid"
            script.write_text(
                _FAKE_APP.format(mode=mode, pid_file=str(self.pid_file)), encoding="utf-8"
            )
            try:
                smoke_test_staged_app(
                    stage_dir,
                    startup_timeout=startup_timeout,
                    stop_timeout=3.0,
                    app_command=[sys.executable, str(script)],
                    # The stand-in has no window to close.
                    close_app=subprocess.Popen.terminate,
                )
            finally:
                if self.pid_file.exists():
                    self.service_pid = int(self.pid_file.read_text())

    def test_passes_when_the_service_ends_with_the_app(self):
        self._smoke_test("ends")

    def test_fails_and_cleans_up_when_the_service_stays(self):
        with self.assertRaisesRegex(RuntimeError, "still running(.|\\n)*ready on port"):
            self._smoke_test("stays")
        with self.assertRaises(OSError):
            # Reaches only a process that the cleanup missed.
            os.kill(self.service_pid, signal.SIGTERM)

    def test_fails_with_the_log_when_the_service_never_starts(self):
        with self.assertRaisesRegex(RuntimeError, "Timed out(.|\\n)*the reason in the log"):
            self._smoke_test("never starts", startup_timeout=3.0)

    def test_fails_when_the_app_exits_early(self):
        with self.assertRaisesRegex(RuntimeError, "exited early"):
            self._smoke_test("exits")

    def test_fails_when_the_service_is_unhealthy(self):
        with self.assertRaisesRegex(RuntimeError, "unhealthy"):
            self._smoke_test("unhealthy")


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
                "descpy-windows-x64-v0.1.0/msvcp140.dll",
                "descpy-windows-x64-v0.1.0/vcruntime140.dll",
                "descpy-windows-x64-v0.1.0/vcruntime140_1.dll",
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

    def test_missing_vc_runtime_file_aborts_staging(self):
        # The computers that build and smoke-test have these files in System32, so nothing
        # else notices when the zip lacks one.
        for name in VC_RUNTIME_FILES:
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                flutter_dir = _create_fake_flutter_dir(root)
                (flutter_dir / name).unlink()
                scrcpy_zip, pin = _create_fake_scrcpy_zip(root)
                license_file = root / "LICENSE"
                license_file.write_text("MIT\n", encoding="utf-8")

                with self.assertRaisesRegex(ValueError, f"missing {name}"):
                    stage_bundle(
                        version="0.1.0",
                        flutter_release_dir=flutter_dir,
                        sidecar_dist_dir=_create_fake_sidecar_dir(root),
                        scrcpy_archive=scrcpy_zip,
                        scrcpy_pin=pin,
                        license_file=license_file,
                        stage_parent=root / "stage",
                    )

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
