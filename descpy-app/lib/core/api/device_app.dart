import 'package:flutter/foundation.dart';

/// Whether the user installed an app or it came with the phone.
enum AppKind { user, system }

/// An app on a device that can be opened.
@immutable
class DeviceApp {
  const DeviceApp({
    required this.name,
    required this.package,
    required this.kind,
  });

  final String name;
  final String package;
  final AppKind kind;

  static List<DeviceApp> parseList(Object? body) {
    if (body case {'apps': final List<Object?> items}) {
      final apps = [for (final item in items) _parseOne(item)];
      // Tiles are keyed by package, so a repeated one can't be shown.
      final packages = {for (final app in apps) app.package};
      if (packages.length != apps.length) {
        throw const FormatException('duplicate package');
      }
      return apps;
    }
    throw const FormatException('invalid apps response');
  }

  static DeviceApp _parseOne(Object? item) {
    if (item
        case {
          'name': final String name,
          'package': final String package,
          'kind': final String kindName,
        }
        when name.isNotEmpty && package.isNotEmpty) {
      final kind = AppKind.values.asNameMap()[kindName];
      if (kind != null) {
        return DeviceApp(name: name, package: package, kind: kind);
      }
    }
    throw const FormatException('invalid app');
  }

  @override
  bool operator ==(Object other) =>
      other is DeviceApp &&
      other.name == name &&
      other.package == package &&
      other.kind == kind;

  @override
  int get hashCode => Object.hash(name, package, kind);
}
