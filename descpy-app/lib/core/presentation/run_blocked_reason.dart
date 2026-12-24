import 'package:descpy_app/core/domain/run_target.dart';

/// Why nothing can run on [target], for the user. Null when something can.
String? runBlockedReason(RunTarget target) => switch (target) {
  RunTarget(canMirror: false) => 'descpy has to be ready first.',
  RunTarget(device: _?) => null,
  RunTarget(mustSelect: true) => 'Select a device to run on.',
  _ => 'A ready device is needed.',
};
