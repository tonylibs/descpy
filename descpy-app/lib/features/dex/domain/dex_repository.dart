import 'package:descpy_app/features/dex/domain/dex_settings.dart';

/// The sidecar's part of Dex. Failures throw a `SidecarException`.
abstract interface class DexRepository {
  /// The last-used settings, or defaults on first use. Contacts no device.
  Future<DexSettings> fetchDexSettings();

  /// Starts Dex on [serial] and remembers [settings]. Completes once started.
  Future<void> runDex({required String serial, required DexSettings settings});
}
