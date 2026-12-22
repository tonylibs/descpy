"""Stage, smoke-test, and zip the portable Windows release bundle (stdlib only)."""

import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path

REQUIRED_FLUTTER_FILES = (
    "descpy_app.exe",
    "flutter_windows.dll",
    # Installed by descpy-app/windows/CMakeLists.txt. The smoke test can't notice that they
    # are missing: the computers that build a release have them in System32.
    "msvcp140.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)
REQUIRED_FLUTTER_DIRS = ("data",)
REQUIRED_SCRCPY_FILES = ("scrcpy.exe", "adb.exe", "scrcpy-server", "LICENSE.txt")


def load_scrcpy_pin(pin_path: Path) -> dict[str, str]:
    data = json.loads(pin_path.read_text(encoding="utf-8"))
    for key in ("version", "url", "sha256"):
        value = data.get(key) if isinstance(data, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"scrcpy pin {pin_path} is missing string field '{key}'")
    return {
        "version": data["version"].strip(),
        "url": data["url"].strip(),
        "sha256": data["sha256"].strip().lower(),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def verify_sha256(path: Path, expected: str) -> None:
    actual = sha256_file(path)
    expected_lower = expected.strip().lower()
    if actual != expected_lower:
        raise ValueError(
            f"SHA-256 mismatch for {path.name}: expected {expected_lower}, got {actual}"
        )


def download_file(url: str, destination: Path, *, attempts: int = 3, timeout: float = 60.0) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                with destination.open("wb") as handle:
                    shutil.copyfileobj(response, handle)
            return
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if attempt < attempts:
                time.sleep(attempt)
    raise RuntimeError(f"Failed to download {url} after {attempts} attempts: {last_error}")


def extract_scrcpy_archive(archive_path: Path, destination: Path) -> None:
    """Extract a scrcpy Windows zip into destination, stripping its single root directory."""
    destination.mkdir(parents=True, exist_ok=True)
    dest_resolved = destination.resolve()
    with zipfile.ZipFile(archive_path) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        if not members:
            raise ValueError(f"scrcpy archive {archive_path} is empty")
        top_levels = {Path(info.filename).parts[0] for info in members if Path(info.filename).parts}
        strip_prefix = len(top_levels) == 1 and all(len(Path(i.filename).parts) > 1 for i in members)

        for info in members:
            parts = Path(info.filename).parts
            rel_parts = parts[1:] if strip_prefix else parts
            if not rel_parts or any(part in ("", ".", "..") for part in rel_parts):
                raise ValueError(f"Unsafe archive member path: {info.filename}")
            target = (dest_resolved / Path(*rel_parts)).resolve()
            try:
                target.relative_to(dest_resolved)
            except ValueError as exc:
                raise ValueError(f"Archive member escapes target dir: {info.filename}") from exc
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)

    for required in REQUIRED_SCRCPY_FILES:
        if not (destination / required).is_file():
            raise ValueError(f"Extracted scrcpy archive is missing {required}")
    if not any(destination.glob("*.dll")):
        raise ValueError("Extracted scrcpy archive is missing runtime DLLs")


def write_tools_manifest(tools_dir: Path) -> Path:
    manifest = {
        "scrcpy": {"path": "scrcpy/scrcpy.exe"},
        "adb": {"path": "scrcpy/adb.exe"},
    }
    manifest_path = tools_dir / "tools.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def stage_third_party_notices(scrcpy_dir: Path, notices_dir: Path, scrcpy_version: str) -> None:
    notices_dir.mkdir(parents=True, exist_ok=True)
    scrcpy_license = scrcpy_dir / "LICENSE.txt"
    if not scrcpy_license.is_file():
        raise ValueError("Bundled scrcpy archive is missing LICENSE.txt")
    shutil.copy2(scrcpy_license, notices_dir / "scrcpy-LICENSE.txt")

    notice_text = (
        "Third-Party Software Notices for descpy\n"
        "=======================================\n\n"
        "This portable Windows distribution of descpy bundles third-party software:\n\n"
        f"1. scrcpy v{scrcpy_version} (tools/scrcpy/)\n"
        "   - License: Apache License 2.0 (see scrcpy-LICENSE.txt)\n"
        "   - Source: https://github.com/Genymobile/scrcpy\n"
        "   - The official Windows scrcpy release bundled in tools/scrcpy/ also includes\n"
        "     Android Platform-Tools (adb), FFmpeg, SDL3, and libusb runtime binaries.\n\n"
        "2. Python runtime and Python packages (sidecar/_internal/)\n"
        "   - Bundled with PyInstaller to run descpy-api without a system Python install.\n\n"
        "3. Flutter Windows engine runtime (flutter_windows.dll, data/)\n"
        "   - License: BSD 3-Clause (https://github.com/flutter/flutter)\n\n"
        "4. Microsoft Visual C++ runtime (msvcp140*.dll, vcruntime140*.dll, concrt140.dll)\n"
        "   - Redistributed under the Microsoft Visual Studio license terms.\n"
    )
    (notices_dir / "NOTICE.txt").write_text(notice_text, encoding="utf-8", newline="\n")


def stage_bundle(
    *,
    version: str,
    flutter_release_dir: Path,
    sidecar_dist_dir: Path,
    scrcpy_archive: Path,
    scrcpy_pin: dict[str, str],
    license_file: Path,
    stage_parent: Path,
) -> Path:
    """Verify inputs and assemble the portable Windows bundle directory."""
    verify_sha256(scrcpy_archive, scrcpy_pin["sha256"])

    if not flutter_release_dir.is_dir():
        raise ValueError(f"Flutter release directory not found: {flutter_release_dir}")
    if not sidecar_dist_dir.is_dir():
        raise ValueError(f"Frozen sidecar directory not found: {sidecar_dist_dir}")
    if not license_file.is_file():
        raise ValueError(f"LICENSE file not found: {license_file}")

    stage_dir = stage_parent / f"descpy-windows-x64-v{version}"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(flutter_release_dir, stage_dir, dirs_exist_ok=True)
    for name in REQUIRED_FLUTTER_FILES:
        if not (stage_dir / name).is_file():
            raise ValueError(f"Release bundle is missing {name}")
    for name in REQUIRED_FLUTTER_DIRS:
        if not (stage_dir / name).is_dir():
            raise ValueError(f"Release bundle is missing {name}/")

    sidecar_dir = stage_dir / "sidecar"
    shutil.copytree(sidecar_dist_dir, sidecar_dir)
    if not (sidecar_dir / "descpy-api.exe").is_file():
        raise ValueError("Frozen sidecar bundle is missing sidecar/descpy-api.exe")
    if not (sidecar_dir / "_internal").is_dir():
        raise ValueError("Frozen sidecar bundle is missing sidecar/_internal/")

    tools_dir = stage_dir / "tools"
    scrcpy_dir = tools_dir / "scrcpy"
    extract_scrcpy_archive(scrcpy_archive, scrcpy_dir)
    write_tools_manifest(tools_dir)
    stage_third_party_notices(scrcpy_dir, stage_dir / "THIRD_PARTY_NOTICES", scrcpy_pin["version"])
    shutil.copy2(license_file, stage_dir / "LICENSE")
    return stage_dir


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _snapshot_tree(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*")}


def _http_get_json(host: str, port: int, path: str, timeout: float = 5.0) -> dict:
    connection = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read()
        if response.status != 200:
            raise RuntimeError(f"GET http://{host}:{port}{path} returned HTTP {response.status}")
        return json.loads(body.decode("utf-8"))
    finally:
        connection.close()


def _stop_process(process: subprocess.Popen[bytes] | subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        # Kill the entire process tree so launcher stubs or child processes cannot keep
        # handles open on the temporary data directory or staged bundle.
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            check=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _read_log(log_file) -> str:
    log_file.flush()
    log_file.seek(0)
    return log_file.read()


def smoke_test_staged_bundle(
    stage_dir: Path,
    expected_scrcpy_version: str,
    *,
    startup_timeout: float = 30.0,
    sidecar_command: Sequence[str] | None = None,
) -> None:
    """Start the staged sidecar and verify /health, /scrcpy/version, and migrations."""
    sidecar_exe = stage_dir / "sidecar" / "descpy-api.exe"
    expected_scrcpy_exe = (stage_dir / "tools" / "scrcpy" / "scrcpy.exe").resolve()
    command = (
        list(sidecar_command)
        if sidecar_command is not None
        else [str(sidecar_exe)]
    )

    before_snapshot = _snapshot_tree(stage_dir)
    port = _pick_free_port()
    base_url = f"http://127.0.0.1:{port}"

    with (
        tempfile.TemporaryDirectory(prefix="descpy-smoke-data-") as temp_data,
        tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as log_file,
    ):
        data_dir = Path(temp_data)
        env = dict(os.environ)
        # Prove automatic frozen discovery of ../tools/tools.json.
        env.pop("DESCPY_TOOLS_MANIFEST", None)
        env["DESCPY_DATA_DIR"] = str(data_dir)

        process = subprocess.Popen(
            [*command, "--host", "127.0.0.1", "--port", str(port)],
            cwd=str(data_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + startup_timeout
            health_payload: dict | None = None
            last_error: Exception | None = None
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    _stop_process(process)
                    logs = _read_log(log_file)
                    raise RuntimeError(
                        f"Staged sidecar exited early with code {process.returncode}.\n{logs}"
                    )
                try:
                    health_payload = _http_get_json("127.0.0.1", port, "/health")
                    break
                except (
                    OSError,
                    http.client.HTTPException,
                    RuntimeError,
                    ValueError,
                ) as exc:
                    last_error = exc
                    time.sleep(0.25)

            if health_payload is None:
                _stop_process(process)
                logs = _read_log(log_file)
                raise RuntimeError(
                    f"Timed out waiting for {base_url}/health ({last_error}).\n{logs}"
                )

            if health_payload.get("healthy") is not True:
                _stop_process(process)
                logs = _read_log(log_file)
                raise RuntimeError(
                    f"Smoke test /health reported unhealthy: {health_payload}.\n{logs}"
                )

            try:
                version_payload = _http_get_json("127.0.0.1", port, "/scrcpy/version")
            except (OSError, http.client.HTTPException, RuntimeError, ValueError) as exc:
                _stop_process(process)
                logs = _read_log(log_file)
                raise RuntimeError(
                    f"GET {base_url}/scrcpy/version failed ({exc}).\n{logs}"
                ) from exc
            actual_version = version_payload.get("version")
            actual_path = version_payload.get("path")
            if actual_version != expected_scrcpy_version:
                raise RuntimeError(
                    f"Expected scrcpy version {expected_scrcpy_version!r}, got {actual_version!r}"
                )
            if not isinstance(actual_path, str) or Path(actual_path).resolve() != expected_scrcpy_exe:
                raise RuntimeError(
                    f"Expected bundled scrcpy at {expected_scrcpy_exe}, got {actual_path!r}"
                )

            db_path = data_dir / "descpy.db"
            if not db_path.is_file():
                raise RuntimeError(f"Expected Alembic migrations to create {db_path}")
        finally:
            _stop_process(process)

    _check_unchanged(stage_dir, before_snapshot)


def _close_window(app: subprocess.Popen[bytes]) -> None:
    """Close the app as a user does. Without /F, taskkill only asks its window to close."""
    subprocess.run(
        ["taskkill", "/PID", str(app.pid)],
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=15,
    )


def smoke_test_staged_app(
    stage_dir: Path,
    *,
    startup_timeout: float = 60.0,
    stop_timeout: float = 10.0,
    app_command: Sequence[str] | None = None,
    close_app: Callable[[subprocess.Popen[bytes]], None] = _close_window,
) -> None:
    """Start the staged app and check that its service starts and always ends with it."""
    command = list(app_command) if app_command is not None else [str(stage_dir / "descpy_app.exe")]
    before_snapshot = _snapshot_tree(stage_dir)
    for end_app in (close_app, subprocess.Popen.kill):
        _run_app_once(
            command, end_app, startup_timeout=startup_timeout, stop_timeout=stop_timeout
        )
    _check_unchanged(stage_dir, before_snapshot)


def _run_app_once(
    command: Sequence[str],
    end_app: Callable[[subprocess.Popen[bytes]], None],
    *,
    startup_timeout: float,
    stop_timeout: float,
) -> None:
    with tempfile.TemporaryDirectory(
        prefix="descpy-smoke-app-", ignore_cleanup_errors=True
    ) as temp_data:
        log_path = Path(temp_data) / "logs" / "sidecar.log"
        # An adb server of its own: with the one of a developer, another adb version would
        # restart that server and end running mirrors.
        adb_port = _pick_free_port()
        env = {
            **os.environ,
            "DESCPY_DATA_DIR": temp_data,
            "ANDROID_ADB_SERVER_PORT": str(adb_port),
            # Leave phones with wireless debugging alone.
            "ADB_MDNS_AUTO_CONNECT": "0",
        }
        env.pop("DESCPY_TOOLS_MANIFEST", None)
        app = subprocess.Popen(
            command,
            cwd=temp_data,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            port = _wait_for_app_service(app, log_path, startup_timeout)
            health = _http_get_json_with_retries(port, "/health")
            if health.get("healthy") is not True:
                raise RuntimeError(f"The app's service is unhealthy: {health}")
            # Starts the adb server, which has to end with the app too.
            _http_get_json_with_retries(port, "/devices")

            end_app(app)
            app.wait(timeout=stop_timeout)
            for name, used_port in (("service", port), ("adb server", adb_port)):
                if not _wait_until_closed(used_port, stop_timeout):
                    raise RuntimeError(f"The {name} is still running after the app ended")
        except (RuntimeError, OSError, http.client.HTTPException, ValueError) as exc:
            raise RuntimeError(f"App smoke test: {exc}\n{_read_app_log(log_path)}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"App smoke test: the app did not end\n{_read_app_log(log_path)}"
            ) from exc
        finally:
            _stop_process(app)
            _stop_leftovers(log_path, adb_port, command)


def _wait_for_app_service(
    app: subprocess.Popen[bytes], log_path: Path, startup_timeout: float
) -> int:
    """Return the port from the app's log once its service is ready."""
    deadline = time.monotonic() + startup_timeout
    while time.monotonic() < deadline:
        match = re.search(r"ready on port (\d+)\s", _read_app_log(log_path))
        if match:
            return int(match.group(1))
        if app.poll() is not None:
            raise RuntimeError(
                f"the app exited early with code {app.returncode}. Is another descpy open?"
            )
        time.sleep(0.25)
    raise RuntimeError("Timed out waiting for the app's service")


def _read_app_log(log_path: Path) -> str:
    try:
        return log_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _http_get_json_with_retries(port: int, path: str, timeout: float = 20.0):
    # Windows sometimes resets a connection between two local programs for no reason. And
    # adb fails while another adb, here the one of the app, is starting their server.
    deadline = time.monotonic() + timeout
    while True:
        try:
            return _http_get_json("127.0.0.1", port, path, timeout=timeout)
        except (OSError, http.client.HTTPException, RuntimeError):
            if time.monotonic() > deadline:
                raise
            time.sleep(0.25)


def _is_listening(port: int, attempts: int = 3) -> bool:
    # One refused connection is not enough, for the same reason.
    for _ in range(attempts):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            continue
    return False


def _wait_until_closed(port: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while _is_listening(port):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)
    return True


def _stop_leftovers(log_path: Path, adb_port: int, command: Sequence[str]) -> None:
    """End what outlived the app, which happens only when the smoke test fails."""
    log = _read_app_log(log_path)
    port = re.search(r"ready on port (\d+)\s", log)
    pids = re.findall(r"started as process (\d+)\s", log)
    # Only while its port answers: otherwise the ID may belong to another process by now.
    if port and pids and _is_listening(int(port.group(1))):
        os.kill(int(pids[-1]), signal.SIGTERM)
        _wait_until_closed(int(port.group(1)), 5.0)
    if _is_listening(adb_port):
        adb = Path(command[0]).parent / "tools" / "scrcpy" / "adb.exe"
        subprocess.run(
            [str(adb), "-P", str(adb_port), "kill-server"],
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
        )


def _check_unchanged(stage_dir: Path, before_snapshot: set[str]) -> None:
    after_snapshot = _snapshot_tree(stage_dir)
    if after_snapshot != before_snapshot:
        added = sorted(after_snapshot - before_snapshot)
        removed = sorted(before_snapshot - after_snapshot)
        raise RuntimeError(
            f"Smoke test modified staged bundle directory (added={added}, removed={removed})"
        )


def create_release_archive(stage_dir: Path, output_dir: Path) -> tuple[Path, Path]:
    """Zip stage_dir into output_dir and write SHA256SUMS.txt."""
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"{stage_dir.name}.zip"
    archive_path = output_dir / archive_name
    if archive_path.exists():
        archive_path.unlink()

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(stage_dir.rglob("*")):
            if path.is_file():
                arcname = f"{stage_dir.name}/{path.relative_to(stage_dir).as_posix()}"
                archive.write(path, arcname=arcname)

    digest = sha256_file(archive_path)
    checksums_path = output_dir / "SHA256SUMS.txt"
    checksums_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8", newline="\n")
    return archive_path, checksums_path


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Stage, smoke-test, and zip the portable Windows release bundle."
    )
    parser.add_argument(
        "--version",
        default=os.environ.get("RELEASE_VERSION", ""),
        help="Release version without leading v (defaults to RELEASE_VERSION env var).",
    )
    parser.add_argument(
        "--flutter-release-dir",
        type=Path,
        default=Path("descpy-app/build/windows/x64/runner/Release"),
    )
    parser.add_argument(
        "--sidecar-dist-dir",
        type=Path,
        default=Path("descpy-api/dist/descpy-api"),
    )
    parser.add_argument(
        "--scrcpy-pin",
        type=Path,
        default=Path("descpy-api/packaging/scrcpy-win64.json"),
    )
    parser.add_argument(
        "--license",
        type=Path,
        default=Path("LICENSE"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--stage-dir",
        type=Path,
        default=None,
        help="Parent directory where descpy-windows-x64-v<version>/ is staged.",
    )
    parser.add_argument(
        "--scrcpy-archive",
        type=Path,
        default=None,
        help="Optional local scrcpy zip archive (still verified against scrcpy-win64.json SHA-256).",
    )
    parser.add_argument(
        "--keep-stage",
        action="store_true",
        help="Keep the staged bundle directory after creating the zip.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = parse_args(argv)
        version = args.version.strip()
        if not version:
            raise ValueError("--version or RELEASE_VERSION is required")

        pin = load_scrcpy_pin(args.scrcpy_pin)
        with tempfile.TemporaryDirectory(prefix="descpy-release-work-") as work_dir:
            work_path = Path(work_dir)
            if args.scrcpy_archive is not None:
                scrcpy_archive = args.scrcpy_archive
            else:
                scrcpy_archive = work_path / f"scrcpy-win64-v{pin['version']}.zip"
                download_file(pin["url"], scrcpy_archive)

            stage_parent = args.stage_dir if args.stage_dir is not None else work_path / "stage"
            stage_dir = stage_bundle(
                version=version,
                flutter_release_dir=args.flutter_release_dir,
                sidecar_dist_dir=args.sidecar_dist_dir,
                scrcpy_archive=scrcpy_archive,
                scrcpy_pin=pin,
                license_file=args.license,
                stage_parent=stage_parent,
            )
            smoke_test_staged_bundle(stage_dir, pin["version"])
            smoke_test_staged_app(stage_dir)
            archive_path, checksums_path = create_release_archive(stage_dir, args.output_dir)
            print(f"Created {archive_path} and {checksums_path}")
            if args.stage_dir is not None and not args.keep_stage:
                shutil.rmtree(stage_dir)
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
