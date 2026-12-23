import 'dart:async';

import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// The last health check. Invalidate it to check again.
///
/// It waits while the app starts its own sidecar, and checks again by itself
/// after every start.
final healthProvider = FutureProvider<HealthReport>(
  (ref) => switch (ref.watch(sidecarProvider)) {
    SidecarRunning() => ref.watch(sidecarApiProvider).fetchHealth(),
    SidecarFailed() => throw const SidecarUnreachableException(),
    // Never completes: the next state of the sidecar replaces it.
    SidecarStarting() ||
    SidecarRestarting() => Completer<HealthReport>().future,
  },
);

/// Whether the last health check was good. Stays true during a restart, so that
/// the page can keep what it shows.
final isHealthyProvider = Provider<bool>(
  (ref) => switch (ref.watch(healthProvider)) {
    // Comes first: a failed check still carries the value of the last good one.
    AsyncValue(hasError: true) => false,
    AsyncValue(value: Healthy()) => true,
    _ => false,
  },
);

/// Whether session actions may be used.
final canMirrorProvider = Provider<bool>(
  (ref) =>
      ref.watch(isHealthyProvider) &&
      ref.watch(sidecarProvider) is SidecarRunning,
);
