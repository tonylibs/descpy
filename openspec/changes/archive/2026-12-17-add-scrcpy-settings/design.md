# Design

## Context

See proposal.md for motivation. Existing tools launch argument lists, and the temporary HTTP mirror route uses fixed options. The approved design covers Python models and pure builders only.

## Goals / Non-Goals

Goals: full scrcpy 5.0 coverage, strict per-field validation, exact argument preservation, portable previews, and independently sourced coverage tests.

Non-goals: HTTP endpoints, session management, UI changes, configuration persistence, binary discovery, and cross-option or device compatibility validation.

## Decisions

- Add a frozen Pydantic ScrcpyOptions model in tools/scrcpy_options.py, named so it is not confused with the app's pydantic-settings Settings. Use nullable value fields and false switch defaults so scrcpy owns defaults. Strings remain exact, and invalid types or NULs are rejected.
- Field metadata (CliOption) gives each field one argument mode: switch, value, optional, or optional_bool. Fields use the Switch, Value[T], and OptionalValue[T] aliases. Flags derive from field names; CliOption names a flag only for -K, -M, -G, and --help (field show_help, which avoids shadowing the builtin). CLI_OPTIONS resolves all fields once at import and fails on a field without exactly one CliOption. Required values serialize with equals; optional tcpip/new_display support booleans and validated strings. pause_on_exit (optional_bool) serializes explicit booleans as lowercase values.
- Keep numeric bounds and compound validators aligned with the pinned C and Android parsers. Dynamic encoder names, paths, and app selectors remain strings. Enum choices use literals. Combination validation remains upstream.
- Add pure builders in tools/scrcpy_command.py: build_scrcpy_args(settings), build_scrcpy_command(binary, settings), and format_scrcpy_command(command, platform=None). Sort by field name. Use subprocess.list2cmdline for Windows and shlex.join for POSIX previews.
- Snapshot upstream option names and argument modes independently of runtime field metadata, with source ref and blob SHA. Test every option plus tricky values and real fake-executable argument transport.
- Keep routes, existing launch signatures, and process ownership unchanged. No Flutter contract changes are required because no HTTP model changes.

## Risks / Trade-offs

- Upstream flag drift: pinned version and inventory comparisons make upgrades explicit.
- Validation does not guarantee a working device session: document that scrcpy handles combinations and runtime support.
- Recording paths and adb-affecting options can cause side effects when executed: model and preview are pure, and future HTTP integration must define an allowlist policy.
- Windows preview quoting is process-argument quoting, not cmd.exe or PowerShell escaping: document preview-only use.

## Follow-ups

- build_scrcpy_command keeps the binary path as given, because building must stay pure, while launch_scrcpy resolves it. When the sessions API launches built commands, use one path for both the preview and the launch.
- ScrcpyOptions includes one-shot options (--help, --version, --list-*) and side-effecting ones (--record, adb options). The sessions API should accept a narrower allowlist model that converts to ScrcpyOptions, not ScrcpyOptions itself.

## Migration Plan

Additive Python interfaces only; no deployment migration. Existing callers keep their current behavior.
