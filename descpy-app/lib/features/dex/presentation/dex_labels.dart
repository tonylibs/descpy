import 'package:descpy_app/features/dex/domain/dex_settings.dart';

extension DexResolutionLabel on DexResolution {
  String get label => switch (this) {
    DexResolution.hd => '1280x720',
    DexResolution.fhd => '1920x1080',
    DexResolution.qhd => '2560x1440',
  };
}

extension DexOnCloseLabel on DexOnClose {
  String get label => switch (this) {
    DexOnClose.move => 'Move apps to the phone',
    DexOnClose.close => 'Close apps',
  };
}
