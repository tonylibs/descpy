import 'dart:ui' show CheckedState;

import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);
const offline = Device(
  name: 'Moto G',
  serial: '5E6F',
  state: DeviceState.offline,
);
const twoScreens = DeviceChoices(
  choices: [mainScreen, secondScreen],
  value: '0',
);
const unhealthy = Unhealthy(reason: 'r', hint: 'h');

const failedText = "Couldn't load what descpy can do.";
const noDeviceText = 'A ready device is needed.';
const severalText = 'Select a device to run on.';
const notReadyText = 'descpy has to be ready first.';
const screensFailedText = "Couldn't load these from the device.";

/// Whether the radio button with this name is the chosen one.
bool isChosen(WidgetTester tester, String choice) {
  final data = tester
      .getSemantics(find.bySemanticsLabel(choice))
      .getSemanticsData();
  return data.flagsCollection.isChecked == CheckedState.isTrue;
}

Matcher isFeature({required bool chosen}) =>
    isSemantics(isSelected: chosen, isButton: true, hasTapAction: true);

Future<void> run(WidgetTester tester) => scrollAndTap(tester, find.text('Run'));

ProviderContainer container(WidgetTester tester) =>
    ProviderScope.containerOf(tester.element(find.byType(DescpyApp)));
