import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/presentation/android_needed.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  Device withVersion(String? version) => Device(
    name: 'Pixel 8',
    serial: '1A2B3C4D',
    state: DeviceState.ready,
    androidVersion: version,
  );

  test('names the needed version, and that of the phone if it is known', () {
    expect(
      androidNeeded(withVersion('10'), '11'),
      'Needs Android 11 or later. This phone has Android 10.',
    );
    expect(
      androidNeeded(withVersion(null), '11'),
      'Needs Android 11 or later.',
    );
  });
}
