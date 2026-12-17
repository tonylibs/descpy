import 'dart:async';

import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';

class FakeSidecarApi implements SidecarApi {
  FakeSidecarApi({
    this.health = const Healthy(),
    this.healthError,
    this.mirrorError,
  });

  HealthReport health;
  Exception? healthError;
  Exception? mirrorError;

  /// When set, the matching call does not finish until it completes.
  Completer<void>? healthGate;
  Completer<void>? mirrorGate;

  int healthCalls = 0;
  int mirrorCalls = 0;

  @override
  Future<HealthReport> fetchHealth() async {
    healthCalls++;
    await healthGate?.future;
    if (healthError case final error?) throw error;
    return health;
  }

  @override
  Future<void> openMirror() async {
    mirrorCalls++;
    await mirrorGate?.future;
    if (mirrorError case final error?) throw error;
  }
}
