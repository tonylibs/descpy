import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/core/data/window_mode_json.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

extension on MirrorQuality {
  String get apiValue => switch (this) {
    MirrorQuality.best => 'best',
    MirrorQuality.balanced => 'balanced',
    MirrorQuality.low => 'low',
  };
}

extension on PhoneScreen {
  String get apiValue => switch (this) {
    PhoneScreen.on => 'on',
    PhoneScreen.off => 'off',
  };
}

MirrorSettings parseMirrorSettings(Object? body) {
  if (body
      case {
        'display_id': final int displayId,
        'quality': final Object? quality,
        'audio': final bool audio,
        'phone_screen': final Object? phoneScreen,
        'window_mode': final Object? windowMode,
      }
      when displayId >= 0) {
    return MirrorSettings(
      displayId: displayId,
      quality: parseApiValue(
        quality,
        MirrorQuality.values,
        (it) => it.apiValue,
      ),
      audio: audio,
      phoneScreen: parseApiValue(
        phoneScreen,
        PhoneScreen.values,
        (it) => it.apiValue,
      ),
      windowMode: parseWindowMode(windowMode),
    );
  }
  throw const FormatException('invalid mirror settings');
}

Map<String, Object?> mirrorRunJson(String serial, MirrorSettings settings) => {
  'serial': serial,
  'display_id': settings.displayId,
  'quality': settings.quality.apiValue,
  'audio': settings.audio,
  'phone_screen': settings.phoneScreen.apiValue,
  'window_mode': settings.windowMode.apiValue,
};

List<DeviceDisplay> parseDisplays(Object? body) {
  if (body case {'displays': final List<Object?> items} when items.isNotEmpty) {
    final displays = [for (final item in items) _parseDisplay(item)];
    final ids = {for (final display in displays) display.id};
    if (ids.length != displays.length) {
      throw const FormatException('duplicate display id');
    }
    return displays;
  }
  throw const FormatException('invalid displays response');
}

DeviceDisplay _parseDisplay(Object? item) {
  if (item case {'id': final int id, 'size': final Object? size} when id >= 0) {
    if (size == null) return DeviceDisplay(id: id);
    if (size is String && size.isNotEmpty) {
      return DeviceDisplay(id: id, size: size);
    }
  }
  throw const FormatException('invalid display');
}
