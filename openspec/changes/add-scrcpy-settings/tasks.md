# Tasks

## 1. Typed settings and command construction

- [x] 1.1 Deliver the 112-option model, pure builders, upstream inventory, parameterized validation and argument transport tests, and Python usage documentation; verify focused tests and a regression failure without implementation.

- [x] 1.2 Apply review refactoring: rename to ScrcpyOptions, derive flags from field names, resolve CLI_OPTIONS once, add the optional_bool mode, share validator helpers, split the codec tokenizer, and split the tests by module.

## 2. Integration verification

- [x] 2.1 Run Python lint, formatting and full tests plus strict OpenSpec validation; compare the local scrcpy 5.0 help inventory, exercise generated diagnostics without a device, and record device-test availability.
## Verification results

- Python suite: 349 passed on Windows, including real fake-executable argument transport and Windows command preview round-trip.
- Ruff lint and format checks passed; strict OpenSpec validation and git diff whitespace checks passed.
- Regression checks failed before implementation; two additional float-string regressions failed before their validator correction.
- Installed scrcpy 5.0 help matches all 112 inventory entries and argument modes. Generated --version command succeeds without a device. The README example produces the documented arguments and a correctly quoted Windows preview.
- adb device discovery succeeds and reports zero authorized devices. Real-device mirroring could not be exercised.
- Manual generated mirror launches with a missing serial and without a selector both exceeded the 10-second smoke-test timeout in this environment; subprocess.run killed and waited for each process. No-device mirroring failure behavior is therefore not verified. Existing launch behavior was not changed by this work.

## Workflow follow-up

- Review and archive the change when ready.
