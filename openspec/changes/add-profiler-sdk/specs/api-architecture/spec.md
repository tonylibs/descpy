## ADDED Requirements

### Requirement: Keep the SDK facade outside runtime layers

`descpy_api.sdk` SHALL serve as a curated external Python facade alongside `descpy_api.tools`. It MAY re-export canonical symbols from `domain/` and pure command helpers from `infrastructure/scrcpy/command.py`. Runtime layers (`domain/`, `application/`, `infrastructure/`, `api/`, and `main.py`) SHALL NOT import `descpy_api.sdk` and SHALL continue importing canonical internal modules. The automated layer-boundary check SHALL enforce this rule.

#### Scenario: Runtime layer imports descpy_api.sdk
- **WHEN** a module in `domain/`, `application/`, `infrastructure/`, `api/`, or `main.py` imports `descpy_api.sdk`
- **THEN** the automated architecture boundary check fails and identifies the offending import

#### Scenario: SDK facade re-exports from domain and infrastructure
- **WHEN** `descpy_api.sdk` re-exports `Profiler` symbols from `domain/scrcpy/` and command helpers from `infrastructure/scrcpy/command.py`
- **THEN** the automated architecture boundary check passes and importing `descpy_api.sdk` performs no process, storage, or HTTP app initialization

### Requirement: Support immutable compiler pipeline composition over decorators

`domain/scrcpy/profiler/` SHALL provide `OptionsPipeline` as a pure-domain immutable wrapper implementing `OptionsCompiler` on top of `BaseOptionsCompiler` and `OptionsDecorator`. `OptionsPipeline` SHALL obey all domain dependency rules (no FastAPI, database, settings, or subprocess imports) and SHALL preserve `OptionsDecorator`, `GroupOptionsDecorator`, `build_options_compiler()`, and `DEFAULT_OPTIONS_COMPILER` unchanged.

#### Scenario: Pipeline operates strictly within domain boundaries
- **GIVEN** no HTTP app, binaries, or database are configured
- **WHEN** a caller imports `OptionsPipeline` from `descpy_api.domain.scrcpy.profiler` and composes decorators and hooks
- **THEN** compilation succeeds without outward runtime dependencies and interoperates with existing `OptionsDecorator` subclasses such as `StartAppDecorator`
