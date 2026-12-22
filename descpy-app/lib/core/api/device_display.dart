import 'package:flutter/foundation.dart';

/// An active display reported by a device.
@immutable
class DeviceDisplay {
  const DeviceDisplay({required this.id, this.size});

  /// Fallback main screen before displays load or when loading fails.
  static const main = DeviceDisplay(id: 0);

  final int id;
  final String? size;

  String get label {
    final base = id == 0 ? 'Main screen' : 'Screen $id';
    return size == null ? base : '$base ($size)';
  }

  static List<DeviceDisplay> parseList(Object? body) {
    if (body case {'displays': final List<Object?> items}
        when items.isNotEmpty) {
      final displays = [for (final item in items) _parseOne(item)];
      final ids = {for (final display in displays) display.id};
      if (ids.length != displays.length) {
        throw const FormatException('duplicate display id');
      }
      return displays;
    }
    throw const FormatException('invalid displays response');
  }

  static DeviceDisplay _parseOne(Object? item) {
    if (item case {'id': final int id, 'size': final Object? size}
        when id >= 0) {
      if (size == null) return DeviceDisplay(id: id);
      if (size is String && size.isNotEmpty) {
        return DeviceDisplay(id: id, size: size);
      }
    }
    throw const FormatException('invalid display');
  }

  @override
  bool operator ==(Object other) =>
      other is DeviceDisplay && other.id == id && other.size == size;

  @override
  int get hashCode => Object.hash(id, size);
}
