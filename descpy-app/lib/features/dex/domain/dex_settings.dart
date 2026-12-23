import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:flutter/foundation.dart';

/// Dex virtual display resolution preset.
enum DexResolution {
  hd('1280x720', '1280x720'),
  fhd('1920x1080', '1920x1080'),
  qhd('2560x1440', '2560x1440');

  const DexResolution(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static DexResolution parse(Object? raw) {
    for (final resolution in values) {
      if (resolution.apiValue == raw) return resolution;
    }
    throw FormatException('unknown dex resolution: $raw');
  }
}

/// What happens to apps running on the Dex virtual display when the window closes.
enum DexOnClose {
  move('move', 'Move apps to the phone'),
  close('close', 'Close apps');

  const DexOnClose(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static DexOnClose parse(Object? raw) {
    for (final value in values) {
      if (value.apiValue == raw) return value;
    }
    throw FormatException('unknown dex on_close: $raw');
  }
}

/// Typed settings for running Dex.
@immutable
class DexSettings {
  const DexSettings({
    this.resolution = DexResolution.fhd,
    this.onClose = DexOnClose.move,
    this.audio = true,
    this.windowMode = WindowMode.normal,
  });

  final DexResolution resolution;
  final DexOnClose onClose;
  final bool audio;
  final WindowMode windowMode;

  factory DexSettings.fromJson(Object? body) {
    if (body case {
      'resolution': final Object? resolution,
      'on_close': final Object? onClose,
      'audio': final bool audio,
      'window_mode': final Object? windowMode,
    }) {
      return DexSettings(
        resolution: DexResolution.parse(resolution),
        onClose: DexOnClose.parse(onClose),
        audio: audio,
        windowMode: WindowMode.parse(windowMode),
      );
    }
    throw const FormatException('invalid dex settings');
  }

  Map<String, Object?> toRunJson(String serial) => {
    'serial': serial,
    'resolution': resolution.apiValue,
    'on_close': onClose.apiValue,
    'audio': audio,
    'window_mode': windowMode.apiValue,
  };

  DexSettings copyWith({
    DexResolution? resolution,
    DexOnClose? onClose,
    bool? audio,
    WindowMode? windowMode,
  }) => DexSettings(
    resolution: resolution ?? this.resolution,
    onClose: onClose ?? this.onClose,
    audio: audio ?? this.audio,
    windowMode: windowMode ?? this.windowMode,
  );

  @override
  bool operator ==(Object other) =>
      other is DexSettings &&
      other.resolution == resolution &&
      other.onClose == onClose &&
      other.audio == audio &&
      other.windowMode == windowMode;

  @override
  int get hashCode => Object.hash(resolution, onClose, audio, windowMode);
}
