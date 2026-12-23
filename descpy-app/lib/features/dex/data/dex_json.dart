import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/core/data/window_mode_json.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';

extension on DexResolution {
  String get apiValue => switch (this) {
    DexResolution.hd => '1280x720',
    DexResolution.fhd => '1920x1080',
    DexResolution.qhd => '2560x1440',
  };
}

extension on DexOnClose {
  String get apiValue => switch (this) {
    DexOnClose.move => 'move',
    DexOnClose.close => 'close',
  };
}

DexSettings parseDexSettings(Object? body) {
  if (body case {
    'resolution': final Object? resolution,
    'on_close': final Object? onClose,
    'audio': final bool audio,
    'window_mode': final Object? windowMode,
  }) {
    return DexSettings(
      resolution: parseApiValue(
        resolution,
        DexResolution.values,
        (it) => it.apiValue,
      ),
      onClose: parseApiValue(onClose, DexOnClose.values, (it) => it.apiValue),
      audio: audio,
      windowMode: parseWindowMode(windowMode),
    );
  }
  throw const FormatException('invalid dex settings');
}

Map<String, Object?> dexRunJson(String serial, DexSettings settings) => {
  'serial': serial,
  'resolution': settings.resolution.apiValue,
  'on_close': settings.onClose.apiValue,
  'audio': settings.audio,
  'window_mode': settings.windowMode.apiValue,
};
