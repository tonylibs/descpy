import 'package:descpy_app/core/domain/window_mode.dart';

extension WindowModeLabel on WindowMode {
  String get label => switch (this) {
    WindowMode.normal => 'Normal',
    WindowMode.alwaysOnTop => 'Always on top',
    WindowMode.fullscreen => 'Fullscreen',
  };
}
