import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

/// The sidecar's part of Mirror. Failures throw a `SidecarException`.
abstract interface class MirrorRepository {
  /// The last-used settings, or defaults on first use. Contacts no device.
  Future<MirrorSettings> fetchMirrorSettings();

  /// The active displays of one device, main screen first.
  Future<List<DeviceDisplay>> fetchDeviceDisplays(String serial);

  /// Starts Mirror on [serial] and remembers [settings]. Completes once started.
  Future<void> runMirror({
    required String serial,
    required MirrorSettings settings,
  });
}
