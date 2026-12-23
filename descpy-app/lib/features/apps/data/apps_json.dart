import 'package:descpy_app/features/apps/domain/device_app.dart';

List<DeviceApp> parseApps(Object? body) {
  if (body case {'apps': final List<Object?> items}) {
    final apps = [for (final item in items) _parseApp(item)];
    // Tiles are keyed by package, so a repeated one can't be shown.
    final packages = {for (final app in apps) app.package};
    if (packages.length != apps.length) {
      throw const FormatException('duplicate package');
    }
    return apps;
  }
  throw const FormatException('invalid apps response');
}

DeviceApp _parseApp(Object? item) {
  if (item
      case {
        'name': final String name,
        'package': final String package,
        'kind': final String kindName,
        'asleep': final bool isAsleep,
      }
      when name.isNotEmpty && package.isNotEmpty) {
    final kind = AppKind.values.asNameMap()[kindName];
    if (kind != null) {
      return DeviceApp(
        name: name,
        package: package,
        kind: kind,
        isAsleep: isAsleep,
      );
    }
  }
  throw const FormatException('invalid app');
}
