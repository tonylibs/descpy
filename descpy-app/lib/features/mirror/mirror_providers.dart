import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderException;

/// State of the last "Mirror" click for the device with the given serial; null
/// until the first one, and again after readiness changes.
final mirrorLaunchProvider = NotifierProvider.autoDispose
    .family<MirrorLaunchNotifier, AsyncValue<void>?, String>(
      MirrorLaunchNotifier.new,
    );

class MirrorLaunchNotifier extends Notifier<AsyncValue<void>?> {
  MirrorLaunchNotifier(this.serial);

  final String serial;

  @override
  AsyncValue<void>? build() {
    // Rebuilds on a change, so that an outdated launch message disappears.
    ref.watch(canMirrorProvider);
    return null;
  }

  Future<void> launch() async {
    // The getter returns a new ref after a rebuild, which would look mounted.
    final ref = this.ref;
    state = const AsyncLoading();
    final result = await AsyncValue.guard(
      () => ref.read(sidecarApiProvider).openMirror(serial),
    );
    // Readiness changed or the device is gone, so this result is outdated.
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
