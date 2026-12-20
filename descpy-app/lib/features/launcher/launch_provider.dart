import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/features/launcher/feature_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderException;

/// How the last launch went. Null until the first one, and again after the
/// feature, the device or readiness has changed.
final launchProvider =
    NotifierProvider.autoDispose<LaunchNotifier, AsyncValue<void>?>(
      LaunchNotifier.new,
    );

class LaunchNotifier extends Notifier<AsyncValue<void>?> {
  @override
  AsyncValue<void>? build() {
    // Rebuilds on a change, so that an outdated message disappears.
    if (ref.watch(canMirrorProvider)) {
      ref
        ..watch(chosenFeatureProvider.select((feature) => feature?.id))
        ..watch(targetDeviceProvider.select((device) => device?.serial));
    }
    return null;
  }

  /// Runs the chosen feature on the target device with the shown options.
  Future<void> launch() async {
    // The getter returns a new ref after a rebuild, which would look mounted.
    final ref = this.ref;
    final feature = ref.read(chosenFeatureProvider);
    final device = ref.read(targetDeviceProvider);
    if (feature == null || device == null) return;
    final options = {
      for (final option in ref.read(shownOptionsProvider))
        option.id: option.value,
    };
    state = const AsyncLoading();
    final result = await AsyncValue.guard(
      () => ref
          .read(sidecarApiProvider)
          .runFeature(
            featureId: feature.id,
            serial: device.serial,
            options: options,
          ),
    );
    // Something changed meanwhile, so this result is outdated.
    if (!ref.mounted) return;
    state = result;
    if (result.hasError) ref.invalidate(healthProvider);
  }
}

String errorMessage(Object error) => switch (error) {
  SidecarException(:final message) => message,
  // Riverpod wraps errors from other providers, with a full stack trace.
  ProviderException(:final exception) => errorMessage(exception),
  _ => 'unexpected error: $error',
};
