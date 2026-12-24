part of 'camera_bloc.dart';

sealed class CameraEvent {
  const CameraEvent();
}

/// The user sees Camera from now on.
class CameraOpened extends CameraEvent {
  const CameraOpened();
}

/// The user left Camera. Only their edits are kept.
class CameraClosed extends CameraEvent {
  const CameraClosed();
}

/// Loads the saved settings, or drops them while descpy isn't healthy.
class CameraSettingsRequested extends CameraEvent {
  const CameraSettingsRequested();
}

/// The user changed what is set in [changes].
class CameraEdited extends CameraEvent {
  const CameraEdited(this.changes);

  final CameraDraft changes;
}

class CameraRunRequested extends CameraEvent {
  const CameraRunRequested();
}
