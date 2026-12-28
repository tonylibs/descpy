import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/features/audio/domain/audio_support.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final (apiLevel, isTooOld) in [
    (29, true),
    (30, false),
    (35, false),
    // The sidecar checks it again.
    (null, false),
  ]) {
    test('Android with API level $apiLevel is too old: $isTooOld', () {
      final device = Device(
        name: 'Pixel 8',
        serial: '1A2B3C4D',
        state: DeviceState.ready,
        apiLevel: apiLevel,
      );
      expect(device.isTooOldForAudio, isTooOld);
    });
  }
}
