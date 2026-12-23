import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_repositories.dart';
import '../../support/fake_sidecar_api.dart';

ProviderContainer containerWith(SidecarLaunch? launch) {
  final container = ProviderContainer.test(
    overrides: [
      ...repositoriesFrom(FakeSidecarApi()),
      appConfigProvider.overrideWithValue(
        AppConfig(
          sidecarBaseUrl: Uri.parse('http://127.0.0.1:9'),
          sidecarLaunch: launch,
        ),
      ),
    ],
  );
  container.listen(sidecarProvider, (_, _) {});
  return container;
}

void main() {
  test('always counts as running when someone else starts it', () async {
    final container = containerWith(null);
    expect(container.read(sidecarProvider), isA<SidecarRunning>());

    container.read(sidecarProvider.notifier).startAgain();
    await pumpEventQueue();

    expect(container.read(sidecarProvider), isA<SidecarRunning>());
  });

  test('reports the start of its own, also when started again', () async {
    final container = containerWith(
      const SidecarLaunch(executable: 'C:/none.exe'),
    );
    expect(container.read(sidecarProvider), isA<SidecarStarting>());
    await pumpEventQueue();
    expect(container.read(sidecarProvider), isA<SidecarFailed>());

    container.read(sidecarProvider.notifier).startAgain();
    expect(container.read(sidecarProvider), isA<SidecarStarting>());
    await pumpEventQueue();
    expect(container.read(sidecarProvider), isA<SidecarFailed>());
  });
}
