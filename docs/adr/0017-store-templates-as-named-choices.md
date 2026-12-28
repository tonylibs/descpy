# ADR-0017: Store templates as named choices, not as scrcpy settings

**Date**: 2026-12-27
**Status**: accepted
**Deciders**: Project owner; Claude Code (proposal)

## Context

Users can save their own templates for opening apps. [ADR-0010](0010-introduce-grouped-scrcpy-profiler-layer.md) names a possible way to store them: the `Profiler` as JSON. [ADR-0009](0009-model-mirror-and-dex-as-dedicated-features.md) stores the settings of Mirror and Dex differently, as typed columns with named choices. A template offers a few choices with names such as "Tablet" or "Balanced", while a `Profiler` holds the numbers behind them. What is stored has to stay readable after an update of descpy or scrcpy.

## Decision

A template is a set of named choices. The API, the database (one column per choice) and the app use only these names. The sidecar turns them into a `Profiler` each time an app is opened, and never stores a `Profiler` or a scrcpy setting. The built-in template is the same type, defined in code. Later kinds of templates follow this too.

## Alternatives Considered

### Alternative 1: Store the `Profiler` as JSON
- **Pros**: One column for every kind of template. No migration for a new option.
- **Cons**: Saved templates keep old numbers when "Phone" or "Balanced" changes. The form has to guess the choice from the numbers. Renaming a `Profiler` field breaks saved data.
- **Why not**: It ties stored data to an internal model that changes with scrcpy.

### Alternative 2: Store the named choices as JSON
- **Pros**: No migration for a new option, and stable names.
- **Cons**: The database can't give a new option a default for old templates, and stored data has a second format next to the settings tables.
- **Why not**: Mirror, Dex and Camera already use columns, and new options are rare.

## Consequences

### Positive
- Improving a choice, or adapting it to a new scrcpy, also improves saved templates.
- No stored value can bring in a scrcpy flag that the sidecar doesn't offer.
- Templates work like the settings of the built-in features.

### Negative
- Each new option needs a migration, and a change in both projects.
- Users can't save a value of their own, such as an exact size, until there is a field for it.

### Risks
- **A choice is removed or renamed**: saved templates would hold an unknown name. Mitigate by falling back to the built-in template's value for this field, and by renaming in a migration.
- **A changed choice surprises users**: their templates behave differently after an update. Mitigate by naming such changes in the release notes.
