import 'package:equatable/equatable.dart';

/// Whether the user installed an app or it came with the phone.
enum AppKind { user, system }

/// An app on a device that can be opened.
class DeviceApp extends Equatable {
  const DeviceApp({
    required this.name,
    required this.package,
    required this.kind,
    this.isAsleep = false,
  });

  final String name;
  final String package;
  final AppKind kind;

  /// The phone disabled it until it is opened again. Its name isn't known then,
  /// so [name] is its package.
  final bool isAsleep;

  @override
  List<Object?> get props => [name, package, kind, isAsleep];
}
