import 'package:descpy_app/features/apps/domain/device_app.dart';

/// Which apps to show.
enum AppFilter {
  user,
  system,
  all;

  bool includes(DeviceApp app) => switch (this) {
    user => app.kind == AppKind.user,
    system => app.kind == AppKind.system,
    all => true,
  };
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
