import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:descpy_app/features/devices/presentation/devices_section.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_sidecar_notifier.dart';

/// Runs the whole app with the sidecar replaced by what [createApi] returns.
///
/// With [sidecar], the app starts the sidecar itself, as a release does.
Future<void> pumpAppWith(
  WidgetTester tester,
  SidecarApi Function() createApi, {
  FakeSidecarNotifier? sidecar,
}) async {
  await tester.pumpWidget(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [
        sidecarApiProvider.overrideWith((ref) => createApi()),
        if (sidecar != null) sidecarProvider.overrideWith(() => sidecar),
      ],
      child: const DescpyApp(),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> pumpApp(
  WidgetTester tester,
  SidecarApi api, {
  FakeSidecarNotifier? sidecar,
}) => pumpAppWith(tester, () => api, sidecar: sidecar);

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
      .getSemantics(
        find.descendant(
          of: find.byType(DevicesSection),
          matching: find.byIcon(Icons.refresh),
        ),
      )
      .getSemanticsData();
  expect(data.tooltip, 'Refresh devices');
  expect(data.flagsCollection.isButton, isTrue, reason: 'Refresh is a button');
  final canPress = data.hasAction(SemanticsAction.tap);
  expect(data.flagsCollection.isEnabled.toBoolOrNull(), canPress);
  return canPress;
}

Future<void> tapRefresh(WidgetTester tester) =>
    scrollAndTap(tester, find.byTooltip('Refresh devices'));

/// Scrolls to [finder] as a user would, then clicks it.
Future<void> scrollAndTap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// Presses Tab until the control with this text has the keyboard focus.
Future<void> tabTo(WidgetTester tester, String text) async {
  for (var i = 0; i < 30; i++) {
    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.pumpAndSettle();
    final data = tester.getSemantics(find.text(text)).getSemanticsData();
    if (data.flagsCollection.isFocused.toBoolOrNull() ?? false) return;
  }
  fail('Tab never reached "$text"');
}
