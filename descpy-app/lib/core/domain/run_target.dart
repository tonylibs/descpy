import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:equatable/equatable.dart';

/// Whether something can run on a device now, and on which one.
class RunTarget extends Equatable {
  const RunTarget({
    this.isHealthy = false,
    this.canMirror = false,
    this.device,
    this.mustSelect = false,
  });

  /// Not being healthy wins: the devices are outdated then.
  factory RunTarget.of(HealthState health, DevicesState devices) {
    if (!health.isHealthy) return const RunTarget();
    final target = devices.target;
    return RunTarget(
      isHealthy: true,
      canMirror: health.canMirror,
      device: target,
      mustSelect: target == null && devices.ready.isNotEmpty,
    );
  }

  /// Whether descpy works. Stays true while the sidecar restarts.
  final bool isHealthy;

  /// Whether session actions may be used.
  final bool canMirror;

  /// The chosen device, or the only ready one. Null when there is none.
  final Device? device;

  /// Whether several devices are ready and the user has to select one.
  final bool mustSelect;

  @override
  List<Object?> get props => [isHealthy, canMirror, device, mustSelect];
}
