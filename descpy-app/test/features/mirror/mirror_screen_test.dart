import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';

Future<void> pumpApp(WidgetTester tester, FakeSidecarApi api) async {
  await tester.pumpWidget(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [sidecarApiProvider.overrideWithValue(api)],
      child: const DescpyApp(),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('shows the scrcpy version and reports a launched mirror', (
    tester,
  ) async {
    final api = FakeSidecarApi(version: '5.0');
    await pumpApp(tester, api);

    expect(find.text('scrcpy 5.0'), findsOneWidget);
    expect(find.text('launched'), findsNothing);

    await tester.tap(find.text('Open mirror'));
    await tester.pumpAndSettle();

    expect(api.mirrorCalls, 1);
    expect(find.text('launched'), findsOneWidget);
  });

  testWidgets('shows the sidecar error when the mirror cannot be launched', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      mirrorError: const SidecarResponseException('scrcpy unavailable'),
    );
    await pumpApp(tester, api);

    await tester.tap(find.text('Open mirror'));
    await tester.pumpAndSettle();

    expect(find.text('scrcpy unavailable'), findsOneWidget);
    expect(find.text('launched'), findsNothing);
  });

  testWidgets('shows an error when the API client cannot be created', (
    tester,
  ) async {
    await tester.pumpWidget(
      ProviderScope(
        retry: (_, _) => null,
        overrides: [
          sidecarApiProvider.overrideWith(
            (ref) => throw const FormatException('bad URL'),
          ),
        ],
        child: const DescpyApp(),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Open mirror'));
    await tester.pumpAndSettle();

    expect(find.text('launching…'), findsNothing);
    expect(find.textContaining('bad URL'), findsNWidgets(2));
  });

  testWidgets('recovers through refresh after the sidecar was unreachable', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      versionError: const SidecarUnreachableException(),
    );
    await pumpApp(tester, api);

    expect(find.text('sidecar not reachable'), findsOneWidget);

    api.versionError = null;
    await tester.tap(find.byTooltip('Check again'));
    await tester.pumpAndSettle();

    expect(find.text('scrcpy 5.0'), findsOneWidget);
    expect(find.text('sidecar not reachable'), findsNothing);
  });
}
