# ADR-0009: Model Mirror and Dex as dedicated built-in features

**Date**: 2026-12-20
**Status**: accepted, supersedes ADR-0008
**Supersedes**: [ADR-0008](0008-define-features-in-code-as-named-choices.md)
**Deciders**: TonyVu

## Context

[ADR-0008](0008-define-features-in-code-as-named-choices.md) modeled Mirror and Dex as entries in a generic runtime feature catalogue (`Feature`, `Option`, `Choice`, `ScreenOption`), exposed through generic `/features` endpoints with stringly-typed `dict[str, str]` option maps, stored in a generic `feature_choices` EAV table, and rendered by a feature-agnostic Flutter launcher.

After implementing and reviewing that approach, the generic indirection proved to be the wrong trade-off for descpy:
- Built-in modes (Mirror and Dex) are core product capabilities, not a plugin system; forcing every option into stringly-typed named choices hides allowed values, booleans, and integer bounds from FastAPI's OpenAPI schema, hurting scripts and AI agents.
- Device-specific queries such as listing active displays had to be routed through a generic `depends_on_device` option-choices endpoint instead of a direct device resource (`GET /devices/{serial}/displays`).
- The Flutter app could not give Mirror and Dex dedicated feature modules, typed models, or tailored controls without breaking the "app knows nothing about features" rule.

The constraint from [ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) still holds: the sidecar must never accept raw scrcpy flags from clients.

## Decision

Model Mirror and Dex as explicit, hard-coded built-in features across every layer of the sidecar and Flutter app:
- Define strongly typed domain models (`MirrorSettings`, `DexSettings`, and their enums) that map directly to validated `ScrcpyOptions`.
- Expose dedicated, self-documenting endpoints (`GET /mirror/settings`, `POST /mirror/run`, `GET /dex/settings`, `POST /dex/run`, and `GET /devices/{serial}/displays`) with typed Pydantic request/response models and `extra="forbid"`.
- Store last-used settings in dedicated SQLite tables (`mirror_settings`, `dex_settings`) with per-field fallback to defaults when a stored value is no longer valid.
- Build dedicated feature modules in Flutter (`lib/features/mirror/` and `lib/features/dex/`) using typed Dart models, sharing only generic UI primitives in `lib/core/ui/`.

## Alternatives Considered

### Alternative 1: Keep the generic feature catalogue (ADR-0008)
- **Pros**: adding another simple radio-button option only edits one catalogue file.
- **Cons**: hides types and allowed values from OpenAPI, forces booleans/integers into strings, turns display listing into a generic option-choices endpoint, and prevents feature-specific UI controls in Flutter.
- **Why not**: Mirror and Dex are permanent core features whose UX and options will diverge (e.g., display picker, resolution, future app launcher or recording controls), and non-GUI clients need a typed API contract.

### Alternative 2: Keep `/features` endpoints internally generic, build dedicated Flutter UI only
- **Pros**: avoids rewriting the Python sidecar.
- **Cons**: leaves scripts and AI agents with an untyped `dict[str, str]` API and duplicates feature definitions between a generic Python catalogue and hard-coded Dart screens.
- **Why not**: API consumers (scripts, AI agents) and the Flutter app both benefit from one explicit, typed contract per feature.

## Consequences

### Positive
- OpenAPI documents the exact endpoints, fields, types, allowed enums, integer ranges, and defaults for Mirror, Dex, and device displays.
- Pydantic validates all client inputs directly without custom string-lookup errors, while still forbidding raw scrcpy flags.
- `lib/features/mirror/` and `lib/features/dex/` can each evolve tailored controls, layouts, and copy independently.
- Future user templates (DESCPY-5) can reference a built-in feature kind (`mirror` or `dex`) plus its typed settings schema.

### Negative
- Adding a new built-in feature or option requires updating domain models, API schemas, an Alembic migration, and the corresponding Flutter feature module and Dart models.
- The Dart client models and Python Pydantic schemas must be kept in sync in the same PR (until `openapi.json` contract testing is added with the sessions API).

### Risks
- **Schema drift between Python and Dart**: mitigate by changing both in the same PR and covering JSON serialization/deserialization in unit tests on both sides.
- **Outdated stored enum values after future option changes**: mitigate by validating each stored column independently on read and falling back per field to defaults without discarding other valid settings.
