import 'package:equatable/equatable.dart';

/// A failed sidecar call, with a [message] that is safe to show to the user.
sealed class SidecarException extends Equatable implements Exception {
  const SidecarException(this.message);

  final String message;

  @override
  List<Object?> get props => [message];

  @override
  String toString() => message;
}

/// No usable answer arrived: the sidecar is down or did not respond in time.
class SidecarUnreachableException extends SidecarException {
  const SidecarUnreachableException() : super('sidecar not reachable');
}

/// The sidecar answered with an error or with something unexpected.
class SidecarResponseException extends SidecarException {
  const SidecarResponseException(super.message, {this.statusCode});

  /// The HTTP status of an error. Null for something unexpected.
  final int? statusCode;

  @override
  List<Object?> get props => [message, statusCode];
}
