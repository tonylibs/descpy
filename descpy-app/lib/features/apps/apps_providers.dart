import 'dart:async';

import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Loads the apps of one device into [savedAppsProvider]. Invalidate it to load
/// them again. Watch it only while that device and descpy are ready.
final deviceAppsProvider = FutureProvider.autoDispose.family<void, String>((
  ref,
  serial,
) async {
  try {
    final apps = await ref
        .watch(appsRepositoryProvider)
        .fetchDeviceApps(serial);
    if (ref.mounted) ref.read(savedAppsProvider.notifier).save(serial, apps);
  } on SidecarException {
    if (ref.mounted) ref.read(healthMonitorProvider).check();
    rethrow;
  }
});

/// The last list of each device by serial, kept while the app runs so that it
/// can be shown at once on the next visit.
final savedAppsProvider =
    NotifierProvider<SavedAppsNotifier, Map<String, List<DeviceApp>>>(
      SavedAppsNotifier.new,
    );

class SavedAppsNotifier extends Notifier<Map<String, List<DeviceApp>>> {
  @override
  Map<String, List<DeviceApp>> build() => const {};

  void save(String serial, List<DeviceApp> apps) =>
      state = {...state, serial: List.unmodifiable(apps)};
}

/// The device whose apps are shown: the target device, or the last one while no
/// device is ready. Null when the user has to attach or select a device.
final shownDeviceProvider =
    NotifierProvider.autoDispose<ShownDeviceNotifier, Device?>(
      ShownDeviceNotifier.new,
    );

class ShownDeviceNotifier extends Notifier<Device?> {
  @override
  Device? build() {
    // The devices are watched only while ready, as `devicesProvider` asks for.
    if (!ref.watch(canMirrorProvider)) return stateOrNull;
    final target = ref.watch(targetDeviceProvider);
    if (target != null) return target;
    final mustSelect = ref.watch(readyDevicesProvider).isNotEmpty;
    return mustSelect ? null : stateOrNull;
  }
}

/// Why no app can be opened or loaded now, or null when it is possible.
final appsBlockedReasonProvider = Provider.autoDispose<String?>((ref) {
  if (!ref.watch(canMirrorProvider)) return 'descpy has to be ready first.';
  if (ref.watch(targetDeviceProvider) != null) return null;
  if (ref.watch(readyDevicesProvider).isNotEmpty) {
    return 'Select a device to see its apps.';
  }
  final shown = ref.watch(shownDeviceProvider);
  return shown == null
      ? 'A ready device is needed.'
      : "${shown.name} isn't connected.";
});

/// The apps to show, and how loading them goes.
@immutable
class ShownApps {
  const ShownApps({
    required this.apps,
    required this.isLoading,
    required this.hasFailed,
  });

  /// The last list, or null when the device's apps were never loaded.
  final List<DeviceApp>? apps;
  final bool isLoading;

  /// The last attempt to load them failed.
  final bool hasFailed;
}

/// The apps of the shown device. Watching it loads them when that is possible.
final shownAppsProvider = Provider.autoDispose<ShownApps>((ref) {
  final serial = ref.watch(
    shownDeviceProvider.select((device) => device?.serial),
  );
  final canLoad = ref.watch(appsBlockedReasonProvider) == null;
  final loading = serial != null && canLoad
      ? ref.watch(deviceAppsProvider(serial))
      : null;
  final saved = ref.watch(savedAppsProvider);
  return ShownApps(
    apps: saved[serial],
    isLoading: loading?.isLoading ?? false,
    // Retrying keeps the previous error until it has ended.
    hasFailed: loading != null && loading.hasError && !loading.isLoading,
  );
});

/// Which apps to show.
enum AppFilter {
  user('User', 'User apps', 'user apps'),
  system('System', 'System apps', 'system apps'),
  all('All', 'All apps', 'apps');

  const AppFilter(this.label, this.title, this.noun);

  final String label;

  /// Names the shown apps, before their number.
  final String title;

  /// Names what is missing when there are none.
  final String noun;

  bool includes(DeviceApp app) => switch (this) {
    user => app.kind == AppKind.user,
    system => app.kind == AppKind.system,
    all => true,
  };
}

final appFilterProvider = NotifierProvider<AppFilterNotifier, AppFilter>(
  AppFilterNotifier.new,
);

class AppFilterNotifier extends Notifier<AppFilter> {
  @override
  AppFilter build() => AppFilter.user;

  void select(AppFilter filter) => state = filter;
}

/// The apps of [filter] whose name or package contains [search], in order.
List<DeviceApp> matchingApps(
  List<DeviceApp> apps, {
  required AppFilter filter,
  required String search,
}) {
  final text = search.trim().toLowerCase();
  return [
    for (final app in apps)
      if (filter.includes(app) &&
          (app.name.toLowerCase().contains(text) ||
              app.package.toLowerCase().contains(text)))
        app,
  ];
}

/// How long an app counts as opening at least. The sidecar answers before the
/// window is there, and can't tell when it is, so this is an estimate. Without
/// it, users would click again and get a second window.
const minOpeningTime = Duration(seconds: 3);

/// The apps that are opening, and the one that failed last.
@immutable
class AppLaunches {
  const AppLaunches({this.opening = const {}, this.failed});

  final Set<DeviceApp> opening;
  final DeviceApp? failed;

  bool isOpening(DeviceApp app) =>
      opening.any((other) => other.package == app.package);
}

/// Starts empty again when the shown device or readiness changes.
final appLaunchProvider =
    NotifierProvider.autoDispose<AppLaunchNotifier, AppLaunches>(
      AppLaunchNotifier.new,
    );

class AppLaunchNotifier extends Notifier<AppLaunches> {
  @override
  AppLaunches build() {
    ref.watch(shownDeviceProvider.select((device) => device?.serial));
    ref.watch(appsBlockedReasonProvider);
    return const AppLaunches();
  }

  /// Opens [app] on the shown device, unless it is opening already.
  Future<void> open(DeviceApp app) async {
    // Capture ref before `await`: Riverpod reuses the notifier across rebuilds.
    final ref = this.ref;
    final device = ref.read(shownDeviceProvider);
    final isBlocked = ref.read(appsBlockedReasonProvider) != null;
    if (device == null || isBlocked || state.isOpening(app)) return;

    state = AppLaunches(opening: {...state.opening, app});
    final minimum = Future<void>.delayed(minOpeningTime);
    final result = await AsyncValue.guard(
      () => ref
          .read(appsRepositoryProvider)
          .runApp(serial: device.serial, package: app.package),
    );
    if (result.hasError && ref.mounted) ref.read(healthMonitorProvider).check();
    await minimum;
    if (!ref.mounted) return;
    state = AppLaunches(
      opening: {
        for (final other in state.opening)
          if (other.package != app.package) other,
      },
      failed: result.hasError ? app : state.failed,
    );
  }
}
