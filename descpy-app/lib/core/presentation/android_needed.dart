import 'package:descpy_app/core/domain/device.dart';

/// Tells the user that something needs Android [release], which [device] is too
/// old for.
String androidNeeded(Device device, String release) {
  final needed = 'Needs Android $release or later.';
  final version = device.androidVersion;
  return version == null ? needed : '$needed This phone has Android $version.';
}
