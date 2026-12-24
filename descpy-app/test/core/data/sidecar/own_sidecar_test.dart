import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_repositories.dart';
import '../../../support/fake_sidecar_api.dart';

Sidecar sidecarWith(SidecarLaunch? launch) => ProviderContainer.test(
  overrides: [
    ...repositoriesFrom(FakeSidecarApi()),
    appConfigProvider.overrideWithValue(
      AppConfig(
        sidecarBaseUrl: Uri.parse('http://127.0.0.1:9'),
        sidecarLaunch: launch,
      ),
    ),
  ],
).read(sidecarProvider);

void main() {
  test('always counts as running when someone else starts it', () async {
    final sidecar = sidecarWith(null);
    expect(sidecar.state, isA<SidecarRunning>());

    sidecar.startAgain();
    await pumpEventQueue();

    expect(sidecar.state, isA<SidecarRunning>());
    expect(await sidecar.states.first, isA<SidecarRunning>());
  });

  test('reports the start of its own, also when started again', () async {
    final sidecar = sidecarWith(const SidecarLaunch(executable: 'C:/none.exe'));
    final seen = <SidecarState>[];
    sidecar.states.listen(seen.add);
    expect(sidecar.state, isA<SidecarStarting>());
    await pumpEventQueue();
    expect(sidecar.state, isA<SidecarFailed>());

    sidecar.startAgain();
    expect(sidecar.state, isA<SidecarStarting>());
    await pumpEventQueue();
    expect(sidecar.state, isA<SidecarFailed>());
    expect(seen, const [
      SidecarStarting(),
      SidecarFailed(SidecarFailure.filesMissing),
      SidecarStarting(),
      SidecarFailed(SidecarFailure.filesMissing),
    ]);
  });
}
