import 'package:descpy_app/core/domain/device.dart';
import 'package:equatable/equatable.dart';

/// The attached devices, the selected one, and how following them goes.
class DevicesState extends Equatable {
  const DevicesState({
    this.devices,
    this.error,
    this.stackTrace,
    this.isLoading = false,
    this.isReconnecting = false,
    this.selectedSerial,
  });

  /// The last list, or null when there is none or it can't be loaded.
  final List<Device>? devices;

  /// Why the devices can't be loaded. Kept while they are requested again.
  final Object? error;

  /// Where [error] comes from, for the log.
  final StackTrace? stackTrace;

  /// Whether the first list after a start or a refresh is awaited.
  final bool isLoading;

  /// The connection was lost; [devices] is the last list and may be outdated.
  final bool isReconnecting;

  /// The device the user chose. Null again once that device isn't ready any more.
  final String? selectedSerial;

  List<Device> get ready => [...?devices?.where((device) => device.isReady)];

  /// The chosen device while it is attached and ready, otherwise null.
  Device? get selected =>
      ready.where((device) => device.serial == selectedSerial).firstOrNull;

  /// The device to run something on: the chosen one, or the only ready one.
  Device? get target => selected ?? ready.singleOrNull;

  @override
  List<Object?> get props => [
    devices,
    error,
    isLoading,
    isReconnecting,
    selectedSerial,
  ];
}
