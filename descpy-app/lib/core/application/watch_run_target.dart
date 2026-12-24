import 'dart:async';

import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/run_target.dart';

RunTarget currentRunTarget(HealthMonitor health, DeviceMonitor devices) =>
    RunTarget.of(health.state, devices.state);

/// Where something can run now, and then every change, without repeats.
///
/// Each value is made from the current state of both monitors, so that it never
/// mixes an old and a new one.
Stream<RunTarget> watchRunTarget(HealthMonitor health, DeviceMonitor devices) =>
    Stream<RunTarget>.multi((listener) {
      void update(Object _) => listener.add(currentRunTarget(health, devices));
      final changes = [
        health.states.listen(update),
        devices.states.listen(update),
      ];
      listener.onCancel = () {
        for (final change in changes) {
          unawaited(change.cancel());
        }
      };
    }).distinct();
