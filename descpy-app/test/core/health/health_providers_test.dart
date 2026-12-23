import 'dart:async';

import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/fake_sidecar_notifier.dart';

ProviderContainer containerWith(
  FakeSidecarApi api, {
  FakeSidecarNotifier? sidecar,
}) {
  final container = ProviderContainer.test(
    retry: (_, _) => null,
    overrides: [
      sidecarApiProvider.overrideWithValue(api),
      if (sidecar != null) sidecarProvider.overrideWith(() => sidecar),
    ],
  );
  container.listen(canMirrorProvider, (_, _) {});
  return container;
}

void main() {
  test('cannot mirror until the first check has finished', () async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final container = containerWith(api);

    expect(container.read(canMirrorProvider), isFalse);

    api.healthGate!.complete();
    await pumpEventQueue();
    expect(container.read(canMirrorProvider), isTrue);
  });

  test('cannot mirror while unhealthy', () async {
    final container = containerWith(
      FakeSidecarApi(
        health: const Unhealthy(reason: 'r', hint: 'h'),
      ),
    );
    await pumpEventQueue();

    expect(container.read(canMirrorProvider), isFalse);
  });

  test('cannot mirror when a check fails after an earlier success', () async {
    final api = FakeSidecarApi();
    final container = containerWith(api);
    await pumpEventQueue();
    expect(container.read(canMirrorProvider), isTrue);

    api.healthError = const SidecarUnreachableException();
    container.invalidate(healthProvider);
    await pumpEventQueue();

    expect(container.read(canMirrorProvider), isFalse);
  });

  group("with the app's own sidecar", () {
    test('health is not asked for before the sidecar runs', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecarNotifier();
      final container = containerWith(api, sidecar: sidecar);
      await pumpEventQueue();

      expect(api.healthCalls, 0);
      expect(container.read(canMirrorProvider), isFalse);

      sidecar.become(const SidecarRunning());
      await pumpEventQueue();

      expect(api.healthCalls, 1);
      expect(container.read(canMirrorProvider), isTrue);
    });

    test('a restart blocks actions but keeps the last health', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecarNotifier(const SidecarRunning());
      final container = containerWith(api, sidecar: sidecar);
      container.listen(isHealthyProvider, (_, _) {});
      await pumpEventQueue();

      sidecar.become(const SidecarRestarting());
      await pumpEventQueue();
      expect(container.read(isHealthyProvider), isTrue);
      expect(container.read(canMirrorProvider), isFalse);
      expect(api.healthCalls, 1);

      // What is wrong now may differ from before.
      api.health = const Unhealthy(reason: 'r', hint: 'h');
      sidecar.become(const SidecarRunning());
      await pumpEventQueue();
      expect(api.healthCalls, 2);
      expect(container.read(isHealthyProvider), isFalse);
      expect(container.read(canMirrorProvider), isFalse);
    });

    test('a failed sidecar counts as unreachable', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecarNotifier(const SidecarRunning());
      final container = containerWith(api, sidecar: sidecar);
      await pumpEventQueue();

      sidecar.become(const SidecarFailed(SidecarFailure.keptStopping));
      await pumpEventQueue();

      expect(
        container.read(healthProvider).error,
        isA<SidecarUnreachableException>(),
      );
      expect(container.read(canMirrorProvider), isFalse);
      expect(api.healthCalls, 1);
    });
  });
}
