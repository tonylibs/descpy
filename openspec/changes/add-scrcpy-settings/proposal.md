# Proposal

## Why

Callers need a typed representation of scrcpy options that produces consistent process arguments without accepting arbitrary flags. The current mirror options are hardcoded.

## What Changes

- Add flat ScrcpySettings covering every scrcpy 5.0 option with field-level validation.
- Add pure argument, command, and platform-specific display-string builders.
- Record the upstream option inventory and test coverage, syntax, quoting, and real process argument preservation.
- Document Python usage; keep existing HTTP routes unchanged.

## Capabilities

### New Capabilities

- `scrcpy-settings`: Validated Python scrcpy options and deterministic command generation.

### Modified Capabilities

None.

## Impact

Python tools layer, tests, and API README. No HTTP contract, Flutter, process lifecycle, or binary resolution changes.
