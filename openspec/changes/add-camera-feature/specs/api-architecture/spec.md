## MODIFIED Requirements

### Requirement: Compile with a replaceable chain of group decorators

`OptionsCompiler` SHALL compile a Profiler and a mapping of options to a new mapping. `BaseOptionsCompiler` SHALL copy the given mapping. Decorators SHALL compile with their delegate first and then apply their own translations, so that the outermost decorator runs last. The default chain SHALL include every Profiler group: `display`, `virtual_display`, `camera`, `video`, `audio`, `window`, and `device`.

#### Scenario: One group is compiled in isolation
- **GIVEN** a group decorator wrapping `BaseOptionsCompiler` and a mapping containing a target serial
- **WHEN** the decorator compiles a Profiler containing that group
- **THEN** its output contains the group's translated options and the supplied serial, and the caller's input mapping remains unchanged

#### Scenario: Camera group in the default chain
- **WHEN** a Profiler with a camera group is compiled without a custom compiler
- **THEN** the resulting options contain the camera source
