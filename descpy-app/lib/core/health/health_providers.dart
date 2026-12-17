import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// The last health check. Invalidate it to check again.
final healthProvider = FutureProvider<HealthReport>(
  (ref) => ref.watch(sidecarApiProvider).fetchHealth(),
);

/// Whether session actions may be used.
final canMirrorProvider = Provider<bool>(
  (ref) => switch (ref.watch(healthProvider)) {
    // Comes first: a failed check still carries the value of the last good one.
    AsyncValue(hasError: true) => false,
    AsyncValue(value: Healthy()) => true,
    _ => false,
  },
);
