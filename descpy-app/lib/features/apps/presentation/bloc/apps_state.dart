part of 'apps_bloc.dart';

class AppsState extends Equatable {
  const AppsState({
    this.target = const RunTarget(),
    this.shownDevice,
    this.lists = const {},
    this.listStatus = LoadStatus.none,
    this.opening = const {},
    this.failed,
    this.icons = const {},
    this.iconVersion = 0,
  });

  /// Where apps can be opened. Nowhere while Apps is closed.
  final RunTarget target;

  /// The device whose apps are shown: the target device, or the last one while no
  /// device is ready. Null when the user has to attach or select a device.
  final Device? shownDevice;

  /// The last list of each device by serial, kept while the app runs so that it
  /// can be shown at once on the next visit.
  final Map<String, List<DeviceApp>> lists;

  /// How loading the list of the shown device goes.
  final LoadStatus listStatus;

  /// The apps that are opening, and the one that failed last.
  final Set<DeviceApp> opening;
  final DeviceApp? failed;

  /// The launcher icons of the shown list by package, as far as they are known.
  final Map<String, Uint8List> icons;

  /// Changes whenever [icons] starts over and they have to be requested again.
  final int iconVersion;

  /// Whether apps can be opened and loaded. The target is the shown device then.
  bool get canOpen => target.canMirror && target.device != null;

  /// The last list, or null when the device's apps were never loaded.
  List<DeviceApp>? get apps => lists[shownDevice?.serial];

  bool isOpening(DeviceApp app) =>
      opening.any((other) => other.package == app.package);

  AppsState copyWith({
    RunTarget? target,
    Device? Function()? shownDevice,
    Map<String, List<DeviceApp>>? lists,
    LoadStatus? listStatus,
    Set<DeviceApp>? opening,
    DeviceApp? Function()? failed,
    Map<String, Uint8List>? icons,
    int? iconVersion,
  }) => AppsState(
    target: target ?? this.target,
    shownDevice: shownDevice == null ? this.shownDevice : shownDevice(),
    lists: lists ?? this.lists,
    listStatus: listStatus ?? this.listStatus,
    opening: opening ?? this.opening,
    failed: failed == null ? this.failed : failed(),
    icons: icons ?? this.icons,
    iconVersion: iconVersion ?? this.iconVersion,
  );

  @override
  List<Object?> get props => [
    target,
    shownDevice,
    lists,
    listStatus,
    opening,
    failed,
    icons,
    iconVersion,
  ];
}
