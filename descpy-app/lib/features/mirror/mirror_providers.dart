import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderException;

final scrcpyVersionProvider = FutureProvider<String>(
  (ref) => ref.watch(sidecarApiProvider).fetchScrcpyVersion(),
);

/// State of the last "Open mirror" click; null until the first one.
final mirrorLaunchProvider =
    NotifierProvider<MirrorLaunchNotifier, AsyncValue<void>?>(
      MirrorLaunchNotifier.new,
    );

class MirrorLaunchNotifier extends Notifier<AsyncValue<void>?> {
  @override
  AsyncValue<void>? build() => null;

  Future<void> launch() async {
    state = const AsyncLoading();
    state = await AsyncValue.guard(
      () => ref.read(sidecarApiProvider).openMirror(),
    );
  }
}

String errorMessage(Object error) => switch (error) {
  SidecarException(:final message) => message,
  // Riverpod wraps errors from other providers, with a full stack trace.
  ProviderException(:final exception) => errorMessage(exception),
  _ => 'unexpected error: $error',
};
