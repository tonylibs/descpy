# ADR-0016: Layer the app around blocs, and use Riverpod only for dependency injection

**Date**: 2026-12-23
**Status**: accepted
**Deciders**: Project owner; Claude Code (proposal)

## Context

The Flutter app holds its state in about 25 Riverpod providers that watch each other. When something is loaded, kept or reset follows from which providers are being watched, which is hard to read from the code and has caused subtle errors with results that arrive late. Models contain JSON and labels, and one API class serves every feature. The planned sessions and templates screens will build on this. The sidecar already has inward layers (ADR-0006), but no ADR covers the structure or the state of the app. The project owner wants the BLoC pattern with Clean Architecture, and Riverpod for dependency injection.

## Decision

1. **Layers**: `core/` and each feature are divided into domain (entities, rules, repository interfaces), application (rules that combine several repositories or outlive one bloc), data (HTTP, JSON, processes) and presentation (blocs and widgets). Dependencies point inward to domain, and data and presentation don't know each other.
2. **State** lives in blocs and cubits from `flutter_bloc`: a Bloc with events where work can overlap, a Cubit for a plain choice.
3. **Shared state** lives in application services that offer the current value and its changes. Blocs never know each other.
4. **Use cases only where there is a rule**: a bloc calls its feature's repository interface directly when a use case would only forward the call.
5. **Riverpod** only creates, replaces and disposes long-lived dependencies, with plain `Provider`s. All other classes get them through constructors.
6. **A test** checks these boundaries through the imports of each file.

## Alternatives Considered

### Alternative 1: Keep Riverpod for state, with stricter rules
- **Pros**: No migration. One library.
- **Cons**: Loading and resetting stay implicit, and the rules can't be checked automatically.
- **Why not**: The project owner wants events and states to be explicit.

### Alternative 2: Blocs that call one shared API client, without further layers
- **Pros**: Fewer files, and a smaller migration.
- **Cons**: JSON and labels stay in the models. Every feature depends on the calls of all others. The rules for health and reconnecting sit next to the HTTP code.
- **Why not**: The project owner wants the app to be layered, and the sidecar already works this way.

### Alternative 3: A use case class for every action
- **Pros**: Every action has the same shape, as ADR-0006 requires in the sidecar.
- **Cons**: About nine classes that only forward one call, each with wiring. In the sidecar, a use case saves settings and applies rules. In the app, the sidecar has already done that.
- **Why not**: It adds steps to read without a rule to find there. A use case can be added when a rule appears.

### Alternative 4: `RepositoryProvider` from `flutter_bloc` for dependency injection
- **Pros**: One library for both. Common in bloc projects.
- **Cons**: Finds dependencies through `BuildContext`, so a missing one fails only at run time. Tests need a new way to replace the sidecar.
- **Why not**: The project owner prefers Riverpod, which already does this in the app and its tests.

## Consequences

### Positive
- Both halves of the project use the same layers and names.
- Each feature lists its events and states in one place, and can be tested without widgets or HTTP.
- A change of the sidecar's JSON touches only the data layer of one feature.
- When state is loaded, kept and reset is written down as code.

### Negative
- More files per feature, and more to learn before the first change.
- Two libraries with overlapping abilities, and contributors have to learn the role of each.

### Risks
- State could move back into Riverpod. The boundary test fails on any provider that isn't a plain one.
- Application services could grow into a place for everything. Only rules that combine several repositories or that several blocs need belong there.
