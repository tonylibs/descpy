part of 'mirror_bloc.dart';

sealed class MirrorEvent {
  const MirrorEvent();
}

/// The user sees Mirror from now on.
class MirrorOpened extends MirrorEvent {
  const MirrorOpened();
}

/// The user left Mirror. Only their edits are kept.
class MirrorClosed extends MirrorEvent {
  const MirrorClosed();
}

/// Loads the saved settings, or drops them while descpy isn't healthy.
class MirrorSettingsRequested extends MirrorEvent {
  const MirrorSettingsRequested();
}

/// Loads the screens of the target device, or drops them when there is none.
class MirrorDisplaysRequested extends MirrorEvent {
  const MirrorDisplaysRequested();
}

/// The user changed what is set in [changes].
class MirrorEdited extends MirrorEvent {
  const MirrorEdited(this.changes);

  final MirrorDraft changes;
}

class MirrorRunRequested extends MirrorEvent {
  const MirrorRunRequested();
}
