# ADR-0014: Read launcher icons with an optional Android helper

**Date**: 2026-12-23
**Status**: proposed
**Deciders**: DESCpy maintainers

## Context

The Apps grid knows app names and packages, but the scrcpy CLI does not report
icons. Android resolves adaptive, vector and split-resource icons at runtime.
Icons should decorate the roster without delaying it or changing launches.

## Decision

An optional, explicitly installed Android helper renders launchable icons using
public Android APIs. Only the sidecar requests them, over the already
authorized ADB transport and in the current Android user. The private loopback
endpoint allows only bounded batches from the device's known app list.

## Alternatives Considered

- Pull whole APKs: transfers unrelated data and still requires reimplementing
  Android resource selection and layered drawing on the desktop.
- A hidden-framework server or a custom scrcpy fork: requires brittle interfaces
  or gives up the stock scrcpy CLI contract in ADR-0001.
- A web icon service: leaks requests for installed apps and cannot reflect the
  current resources of a particular device.

## Consequences

The desktop app, release packaging and normal list/launch paths need no new
dependency. Without an explicitly installed helper or on unsupported devices, the
same letter/sleep fallback remains. In-memory icon data is replaced on refresh.
The helper's builds and platform compatibility are verified separately.
