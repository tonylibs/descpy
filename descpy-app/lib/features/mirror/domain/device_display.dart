import 'package:equatable/equatable.dart';

/// An active display reported by a device.
class DeviceDisplay extends Equatable {
  const DeviceDisplay({required this.id, this.size});

  /// Fallback main screen before displays load or when loading fails.
  static const main = DeviceDisplay(id: 0);

  final int id;
  final String? size;

  @override
  List<Object?> get props => [id, size];
}
