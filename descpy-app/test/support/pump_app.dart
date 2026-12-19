import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:flutter/semantics.dart';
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

/// Puts the system in light or dark mode, also while the app is running.
void useSystemBrightness(WidgetTester tester, Brightness brightness) {
  tester.platformDispatcher.platformBrightnessTestValue = brightness;
  addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
}

/// Whether the button with this label can be pressed, as a screen reader
/// would find it.
bool isButtonEnabled(WidgetTester tester, String label) {
  final data = tester.getSemantics(find.text(label)).getSemanticsData();
  expect(data.label, label);
  expect(data.flagsCollection.isButton, isTrue, reason: '$label is a button');
  final canPress = data.hasAction(SemanticsAction.tap);
  expect(data.flagsCollection.isEnabled.toBoolOrNull(), canPress);
  return canPress;
}

/// Whether the refresh button of the Devices section can be pressed, as a
/// screen reader would find it.
bool isRefreshEnabled(WidgetTester tester) {
  final data = tester
      .getSemantics(find.byIcon(Icons.refresh))
      .getSemanticsData();
  expect(data.tooltip, 'Refresh devices');
  expect(data.flagsCollection.isButton, isTrue, reason: 'Refresh is a button');
  final canPress = data.hasAction(SemanticsAction.tap);
  expect(data.flagsCollection.isEnabled.toBoolOrNull(), canPress);
  return canPress;
}

Future<void> tapRefresh(WidgetTester tester) async {
  await tester.tap(find.byTooltip('Refresh devices'));
  await tester.pumpAndSettle();
}
