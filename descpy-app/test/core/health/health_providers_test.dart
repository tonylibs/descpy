import 'dart:async';

import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';

ProviderContainer containerWith(FakeSidecarApi api) {
  final container = ProviderContainer.test(
    retry: (_, _) => null,
    overrides: [sidecarApiProvider.overrideWithValue(api)],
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
}
