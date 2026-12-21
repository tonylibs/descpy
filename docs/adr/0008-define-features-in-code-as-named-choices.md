# ADR-0008: Define features in code, as options with named choices

**Date**: 2026-12-20
**Status**: superseded by ADR-0009
**Deciders**: TonyVu

## Context

descpy will offer several ways to use scrcpy, starting with Mirror and Dex, each with a few simple options. The app, scripts and AI agents all need to know which options exist, and the sidecar must not accept raw scrcpy arguments, because flags such as `--record` write files ([ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md)). The user's last choices are kept, and user templates will later be a feature plus saved choices.

## Decision

Define each feature in a catalogue in the sidecar's domain layer: its options, the named choices of each option, a default, and the `ScrcpyOptions` fields that each choice sets. Clients read the catalogue from the API, send only choice values, and build their controls from it. Never store features. Store only choice values, by feature and option id, and ignore stored values that the catalogue or the device no longer has.

## Alternatives Considered

### Alternative 1: Store features in the database as built-in templates
- **Pros**: built-in and user templates look the same
- **Cons**: each change to a feature needs a data migration, and users could have outdated copies
- **Why not**: features change with the code that runs them

### Alternative 2: A typed request model for each feature
- **Pros**: types and limits show in the OpenAPI schema
- **Cons**: names, defaults and flags are spread over several places, and the app needs code for each option
- **Why not**: a new option should only touch the catalogue

### Alternative 3: Let clients send `ScrcpyOptions`
- **Pros**: every scrcpy option is available at once
- **Cons**: clients could record to any path or change device settings, and each would invent its own presets
- **Why not**: it breaks the rule against raw arguments

## Consequences

### Positive
- A new feature or option appears in the API and the app without other changes
- A test can build every combination, so a choice can't produce invalid options
- Removing or renaming a choice needs no data migration

### Negative
- Free values, such as a file path or an app to start, don't fit and will need a new kind of option
- Choice values are strings, so the OpenAPI schema doesn't list the allowed ones

### Risks
- **An id that is changed silently resets what users saved**: treat feature, option and choice ids as stable, like names in a public API.
