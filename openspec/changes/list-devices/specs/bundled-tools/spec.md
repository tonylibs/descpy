# Spec Delta

## ADDED Requirements

### Requirement: Resolve adb from the same source as scrcpy
The sidecar SHALL locate adb by the same rules as scrcpy: from the tools manifest when one is configured, without falling back to the `PATH`, and from the `PATH` otherwise.

#### Scenario: Manifest configured
- **WHEN** the manifest names adb as `scrcpy/adb.exe` and the manifest file is in `C:/app/tools/`
- **THEN** the sidecar runs `C:/app/tools/scrcpy/adb.exe`, even if a different adb is on the `PATH`

#### Scenario: Manifest without adb
- **WHEN** the configured manifest names scrcpy but not adb
- **THEN** adb is reported as unavailable, even if an adb is on the `PATH`

### Requirement: Use one adb for all tools
When the sidecar starts scrcpy, it SHALL make scrcpy use the same adb binary as the sidecar, so that listing devices doesn't interrupt a running mirror.

#### Scenario: Different adb versions installed
- **WHEN** the manifest's adb and the one scrcpy would find by itself are different versions, and a device is being mirrored
- **THEN** scrcpy runs with the manifest's adb, and listing devices doesn't end the mirror
