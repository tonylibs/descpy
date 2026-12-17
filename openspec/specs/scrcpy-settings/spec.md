# scrcpy-settings Specification

## Purpose

Allow Python callers to describe scrcpy options with validated values and generate deterministic process arguments and readable command previews.

## Requirements

### Requirement: Typed options for the pinned CLI
The Python interface SHALL represent all 112 scrcpy 5.0 CLI options as flat typed fields, with snake_case names for long options, show_help for --help, and explicit fields for short-only HID shortcuts. Unknown fields, unintended coercions, invalid field values, and NUL characters SHALL be rejected without filesystem access or device discovery.

#### Scenario: Complete option coverage
- **WHEN** a caller provides any option from the recorded scrcpy 5.0 option inventory
- **THEN** the corresponding typed field accepts a valid value and rejects an invalid value

### Requirement: Deterministic argument generation
The builder SHALL emit an argument list ordered alphabetically by field name, using canonical long names except for short-only shortcuts. False switches and absent values SHALL be omitted; explicit zero values SHALL be preserved. Required values SHALL use a single --name=value argument. Option combinations and platform or device support SHALL be checked by scrcpy.

#### Scenario: Text is preserved as one argument
- **WHEN** options include a window title containing spaces, quotes, or shell punctuation
- **THEN** the builder preserves it in one argument without shell interpretation

### Requirement: Optional argument semantics
TCP/IP and new-display options SHALL accept absent or false values for omission, true for a bare flag, and validated strings for valued flags. Pause-on-exit SHALL accept absence for omission and true, false, or if-error for explicit values.

#### Scenario: Explicit false pause mode
- **WHEN** pause-on-exit is false
- **THEN** the builder emits --pause-on-exit=false

### Requirement: Pure command construction and formatting
The command builder SHALL prepend the supplied binary path without resolving it or launching processes. The formatter SHALL support Windows process-argument quoting and POSIX shell quoting, defaulting to the host platform. Execution SHALL use argument lists; the formatted string SHALL be for display.

#### Scenario: Missing executable can be previewed
- **WHEN** a caller builds and formats a command for an executable path that does not exist
- **THEN** the command is returned without filesystem lookup or process creation
