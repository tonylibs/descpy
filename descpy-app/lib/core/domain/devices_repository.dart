import 'package:descpy_app/core/domain/device.dart';

abstract interface class DevicesRepository {
  /// The attached devices now and after every change, by serial.
  ///
  /// The stream fails with a `SidecarUnreachableException` when the connection
  /// can't be made, breaks or stays silent, and with a `SidecarResponseException`
  /// when the sidecar answers with an error or something unreadable. It ends
  /// without an error when the sidecar ends it. Cancel it to close the connection.
  Stream<List<Device>> watchDevices();
}
