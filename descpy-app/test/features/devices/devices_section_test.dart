import 'dart:async';

import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);
const unauthorized = Device(
  name: 'R5CT9999',
  serial: 'R5CT9999',
  state: DeviceState.unauthorized,
);
const offline = Device(
  name: 'Moto G',
  serial: '5E6F',
  state: DeviceState.offline,
);

const emptyText = 'Plug in an Android phone with USB debugging on';
const loadingText = 'Looking for devices…';
const failedText = "Couldn't load devices. Refresh to try again.";
const notReadyText = 'Devices appear here once descpy is ready.';
const unhealthy = Unhealthy(reason: 'r', hint: 'h');

/// Matches a device row by its selection, as screen readers get it.
Matcher isRow({required bool selected}) =>
    isSemantics(isSelected: selected, isButton: true, hasTapAction: true);

void main() {
  testWidgets('shows each state with its serial or hint', (tester) async {
    await pumpApp(
      tester,
      FakeSidecarApi(devices: const [pixel, unauthorized, offline]),
    );

    expect(find.text('Devices'), findsOneWidget);
    expect(find.text('Pixel 8'), findsOneWidget);
    expect(find.text('1A2B3C4D'), findsOneWidget);
    expect(find.text('R5CT9999'), findsOneWidget);
    expect(find.text('Allow USB debugging on your phone'), findsOneWidget);
    expect(find.text('Moto G'), findsOneWidget);
    expect(find.text('Disconnected, reconnect the cable'), findsOneWidget);
    expect(find.text('5E6F'), findsNothing);
    expect(find.text('Mirror'), findsOneWidget);
  });

  testWidgets('tells screen readers the state of each device', (tester) async {
    await pumpApp(
      tester,
      FakeSidecarApi(devices: const [pixel, unauthorized, offline]),
    );

    for (final (name, state) in [
      ('Pixel 8', 'Ready'),
      ('R5CT9999', 'Not authorized'),
      ('Moto G', 'Offline'),
    ]) {
      expect(
        tester.getSemantics(find.text(name)).label,
        allOf(contains(name), contains(state)),
      );
    }
  });

  testWidgets('shows the empty state only after the first load', (
    tester,
  ) async {
    final api = FakeSidecarApi(devices: const [])..devicesGate = Completer();
    await pumpApp(tester, api);

    expect(find.text(loadingText), findsOneWidget);
    expect(find.text(emptyText), findsNothing);
    expect(isRefreshEnabled(tester), isFalse);

    api.devicesGate!.complete();
    await tester.pumpAndSettle();

    expect(find.text(emptyText), findsOneWidget);
    expect(find.text(loadingText), findsNothing);
    expect(isRefreshEnabled(tester), isTrue);
  });

  testWidgets('does not load devices before descpy is ready', (tester) async {
    final api = FakeSidecarApi()..healthGate = Completer();
    await pumpApp(tester, api);

    expect(find.text(loadingText), findsOneWidget);
    expect(isRefreshEnabled(tester), isFalse);
    expect(api.devicesCalls, 0);

    api.healthGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Pixel 8'), findsOneWidget);
  });

  testWidgets('loads the devices once Retry finds the problem fixed', (
    tester,
  ) async {
    final api = FakeSidecarApi(health: unhealthy, devices: const []);
    await pumpApp(tester, api);

    expect(find.text('Devices'), findsOneWidget);
    expect(find.text(notReadyText), findsOneWidget);
    expect(isRefreshEnabled(tester), isFalse);
    expect(api.devicesCalls, 0);

    api
      ..health = const Healthy()
      ..devicesGate = Completer();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text(loadingText), findsOneWidget);

    api
      ..devices = const [pixel]
      ..devicesGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Pixel 8'), findsOneWidget);
  });

  testWidgets('shows no outdated devices after a problem was fixed', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    api
      ..health = unhealthy
      ..devicesError = const SidecarResponseException('adb failed');
    await tapRefresh(tester);
    expect(find.text(notReadyText), findsOneWidget);
    expect(find.text('Pixel 8'), findsNothing);

    api
      ..health = const Healthy()
      ..devicesError = null
      ..devicesGate = Completer();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    expect(find.text(loadingText), findsOneWidget);
    expect(find.text('Pixel 8'), findsNothing);
  });

  testWidgets('refresh keeps the list until the new one arrives', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    api
      ..devices = const [galaxy]
      ..devicesGate = Completer();
    await tapRefresh(tester);
    expect(find.text('Pixel 8'), findsOneWidget);
    expect(isRefreshEnabled(tester), isFalse);

    api.devicesGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Pixel 8'), findsNothing);
    expect(find.text('Galaxy S23'), findsOneWidget);
    expect(isRefreshEnabled(tester), isTrue);
  });

  testWidgets('refresh finds a phone that was plugged in', (tester) async {
    final api = FakeSidecarApi(devices: const []);
    await pumpApp(tester, api);
    expect(find.text(emptyText), findsOneWidget);

    api.devices = const [pixel];
    await tapRefresh(tester);

    expect(find.text('Pixel 8'), findsOneWidget);
    expect(find.text(emptyText), findsNothing);
  });

  testWidgets('replaces the list with a general message when loading fails', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    api.devicesError = const SidecarResponseException('adb devices failed');
    await tapRefresh(tester);

    expect(find.text(failedText), findsOneWidget);
    expect(find.text('Pixel 8'), findsNothing);
    expect(find.textContaining('adb'), findsNothing);
    expect(find.text('Ready'), findsOneWidget);
    expect(api.healthCalls, 2);

    api.devicesError = null;
    await tapRefresh(tester);
    expect(find.text('Pixel 8'), findsOneWidget);
  });

  testWidgets('shows that the service stopped when refresh fails', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    const unreachable = SidecarUnreachableException();
    api
      ..devicesError = unreachable
      ..healthError = unreachable;
    await tapRefresh(tester);

    expect(find.text("descpy service isn't running"), findsOneWidget);
    expect(find.text('Devices'), findsNothing);
  });

  testWidgets('selects one ready device at a time', (tester) async {
    await pumpApp(tester, FakeSidecarApi(devices: const [pixel, galaxy]));
    SemanticsNode row(String name) => tester.getSemantics(find.text(name));
    expect(row('Pixel 8'), isRow(selected: false));

    await tester.tap(find.text('Pixel 8'));
    await tester.pumpAndSettle();
    expect(row('Pixel 8'), isRow(selected: true));
    expect(row('Galaxy S23'), isRow(selected: false));
    expect(find.byIcon(Icons.check), findsOneWidget);

    await tester.tap(find.text('Galaxy S23'));
    await tester.pumpAndSettle();
    expect(row('Pixel 8'), isRow(selected: false));
    expect(row('Galaxy S23'), isRow(selected: true));
    expect(find.byIcon(Icons.check), findsOneWidget);
  });

  testWidgets('selects a device with the keyboard', (tester) async {
    await pumpApp(tester, FakeSidecarApi());

    // The refresh button comes first.
    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();

    expect(
      tester.getSemantics(find.text('Pixel 8')),
      isSemantics(isSelected: true),
    );
  });

  testWidgets('cannot select a device that is not ready', (tester) async {
    await pumpApp(
      tester,
      FakeSidecarApi(devices: const [pixel, unauthorized, offline]),
    );
    await tester.tap(find.text('Pixel 8'));
    await tester.tap(find.text('R5CT9999'));
    await tester.tap(find.text('Moto G'));
    await tester.pumpAndSettle();

    expect(
      tester.getSemantics(find.text('Pixel 8')),
      isSemantics(isSelected: true),
    );
    for (final name in ['R5CT9999', 'Moto G']) {
      expect(
        tester.getSemantics(find.text(name)),
        isSemantics(isSelected: false, hasTapAction: false),
      );
    }
  });

  testWidgets('works in a narrow window with long texts', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi(
      devices: const [
        Device(
          name: "Somebody's extraordinarily long phone name",
          serial: 'adb-R5CT1234567-O3kYuP._adb-tls-connect._tcp',
          state: DeviceState.ready,
        ),
        unauthorized,
        offline,
      ],
    );
    await pumpApp(tester, api);

    // An overflow would already have failed the test.
    await tester.ensureVisible(find.byTooltip('Refresh devices'));
    await tester.pumpAndSettle();
    await tapRefresh(tester);
    expect(api.devicesCalls, 2);
    await tester.ensureVisible(find.text('Mirror'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();
    expect(api.mirroredSerials, hasLength(1));
  });
}
