import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/data/sidecar_events.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_repository.dart';

class HttpDevicesRepository implements DevicesRepository {
  const HttpDevicesRepository(
    this._client, {
    this.silenceLimit = defaultSilenceLimit,
  });

  final SidecarClient _client;

  /// How long a device stream may stay silent before it counts as broken.
  final Duration silenceLimit;

  @override
  Stream<List<Device>> watchDevices() => watchSidecarEvents(
    _client,
    const ['devices', 'events'],
    parse: _parseDevices,
    silenceLimit: silenceLimit,
  );
}

List<Device> _parseDevices(Object? body) {
  final devices = switch (body) {
    {'devices': final List<Object?> items} => [
      for (final item in items) _parseDevice(item),
    ],
    _ => throw const FormatException('invalid devices'),
  };
  // Rows are keyed by serial, so a repeated one can't be shown.
  final serials = {for (final device in devices) device.serial};
  if (serials.length != devices.length) {
    throw const FormatException('duplicate serial');
  }
  return devices;
}

Device _parseDevice(Object? item) {
  if (item is! Map<String, Object?>) {
    throw const FormatException('invalid device');
  }
  // Null when missing too, because a map pattern can't have optional keys.
  final version = (item['android_version'], item['api_level']);
  if ((item, version) case (
    {
      'name': final String name,
      'serial': final String serial,
      'state': final String stateName,
    },
    (final String? androidVersion, final int? apiLevel),
  )) {
    final state = DeviceState.values.asNameMap()[stateName];
    if (state != null) {
      return Device(
        name: name,
        serial: serial,
        state: state,
        androidVersion: androidVersion,
        apiLevel: apiLevel,
      );
    }
  }
  throw const FormatException('invalid device');
}
