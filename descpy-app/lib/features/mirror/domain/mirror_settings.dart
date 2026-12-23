import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:flutter/foundation.dart';

/// Mirror video quality preset.
enum MirrorQuality {
  best('best', 'Best'),
  balanced('balanced', 'Balanced'),
  low('low', 'Low bandwidth');

  const MirrorQuality(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static MirrorQuality parse(Object? raw) {
    for (final quality in values) {
      if (quality.apiValue == raw) return quality;
    }
    throw FormatException('unknown mirror quality: $raw');
  }
}

/// Whether the phone's physical screen stays on while mirroring.
enum PhoneScreen {
  on('on', 'Keep on'),
  off('off', 'Turn off');

  const PhoneScreen(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static PhoneScreen parse(Object? raw) {
    for (final value in values) {
      if (value.apiValue == raw) return value;
    }
    throw FormatException('unknown phone screen: $raw');
  }
}

/// Typed settings for running Mirror.
@immutable
class MirrorSettings {
  const MirrorSettings({
    this.displayId = 0,
    this.quality = MirrorQuality.balanced,
    this.audio = true,
    this.phoneScreen = PhoneScreen.on,
    this.windowMode = WindowMode.normal,
  });

  final int displayId;
  final MirrorQuality quality;
  final bool audio;
  final PhoneScreen phoneScreen;
  final WindowMode windowMode;

  factory MirrorSettings.fromJson(Object? body) {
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
        quality: MirrorQuality.parse(quality),
        audio: audio,
        phoneScreen: PhoneScreen.parse(phoneScreen),
        windowMode: WindowMode.parse(windowMode),
      );
    }
    throw const FormatException('invalid mirror settings');
  }

  Map<String, Object?> toRunJson(String serial) => {
    'serial': serial,
    'display_id': displayId,
    'quality': quality.apiValue,
    'audio': audio,
    'phone_screen': phoneScreen.apiValue,
    'window_mode': windowMode.apiValue,
  };

  MirrorSettings copyWith({
    int? displayId,
    MirrorQuality? quality,
    bool? audio,
    PhoneScreen? phoneScreen,
    WindowMode? windowMode,
  }) => MirrorSettings(
    displayId: displayId ?? this.displayId,
    quality: quality ?? this.quality,
    audio: audio ?? this.audio,
    phoneScreen: phoneScreen ?? this.phoneScreen,
    windowMode: windowMode ?? this.windowMode,
  );

  @override
  bool operator ==(Object other) =>
      other is MirrorSettings &&
      other.displayId == displayId &&
      other.quality == quality &&
      other.audio == audio &&
      other.phoneScreen == phoneScreen &&
      other.windowMode == windowMode;

  @override
  int get hashCode =>
      Object.hash(displayId, quality, audio, phoneScreen, windowMode);
}
