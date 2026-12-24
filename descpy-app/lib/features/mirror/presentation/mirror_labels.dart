import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

extension MirrorQualityLabel on MirrorQuality {
  String get label => switch (this) {
    MirrorQuality.best => 'Best',
    MirrorQuality.balanced => 'Balanced',
    MirrorQuality.low => 'Low bandwidth',
  };
}

extension PhoneScreenLabel on PhoneScreen {
  String get label => switch (this) {
    PhoneScreen.on => 'Keep on',
    PhoneScreen.off => 'Turn off',
  };
}

extension DeviceDisplayLabel on DeviceDisplay {
  String get label {
    final base = id == DeviceDisplay.main.id ? 'Main screen' : 'Screen $id';
    return size == null ? base : '$base ($size)';
  }
}
