import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/core/domain/window_mode.dart';

extension WindowModeJson on WindowMode {
  String get apiValue => switch (this) {
    WindowMode.normal => 'normal',
    WindowMode.alwaysOnTop => 'always_on_top',
    WindowMode.fullscreen => 'fullscreen',
  };
}

WindowMode parseWindowMode(Object? raw) =>
    parseApiValue(raw, WindowMode.values, (mode) => mode.apiValue);
