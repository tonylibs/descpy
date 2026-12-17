import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Runs the whole app with the sidecar replaced by what [createApi] returns.
Future<void> pumpAppWith(
  WidgetTester tester,
  SidecarApi Function() createApi,
) async {
  await tester.pumpWidget(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [sidecarApiProvider.overrideWith((ref) => createApi())],
      child: const DescpyApp(),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> pumpApp(WidgetTester tester, SidecarApi api) =>
    pumpAppWith(tester, () => api);

/// A 240-pixel-wide window with text at twice the normal size.
void useNarrowWindowWithLargeText(WidgetTester tester) {
  tester.view
    ..physicalSize = const Size(240, 600)
    ..devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = 2;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

/// Whether the button with this label can be pressed.
bool isButtonEnabled(WidgetTester tester, String label) => tester
    .widget<ButtonStyleButton>(
      find.ancestor(
        of: find.text(label),
        matching: find.bySubtype<ButtonStyleButton>(),
      ),
    )
    .enabled;

/// Whether the refresh button of the Devices section can be pressed.
bool isRefreshEnabled(WidgetTester tester) =>
    tester
        .widget<IconButton>(
          find.ancestor(
            of: find.byIcon(Icons.refresh),
            matching: find.byType(IconButton),
          ),
        )
        .onPressed !=
    null;

Future<void> tapRefresh(WidgetTester tester) async {
  await tester.tap(find.byTooltip('Refresh devices'));
  await tester.pumpAndSettle();
}
