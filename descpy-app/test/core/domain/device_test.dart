import 'package:descpy_app/core/domain/device.dart';
import 'package:flutter_test/flutter_test.dart';

Device device({
  String name = 'Pixel 8',
  String serial = '1A2B3C4D',
  DeviceState state = DeviceState.ready,
  String? androidVersion = '14',
  int? apiLevel = 34,
}) => Device(
  name: name,
  serial: serial,
  state: state,
  androidVersion: androidVersion,
  apiLevel: apiLevel,
);

void main() {
  test('is equal to a device with the same values', () {
    expect(device(), device());
    expect(device().hashCode, device().hashCode);
  });

  for (final (field, other) in [
    ('name', device(name: 'Pixel 9')),
    ('serial', device(serial: '2B')),
    ('state', device(state: DeviceState.offline)),
    ('Android version', device(androidVersion: null)),
    ('API level', device(apiLevel: 35)),
  ]) {
    test('differs by its $field', () => expect(device(), isNot(other)));
  }
}
