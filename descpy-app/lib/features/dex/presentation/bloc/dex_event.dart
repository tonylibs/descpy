part of 'dex_bloc.dart';

sealed class DexEvent {
  const DexEvent();
}

/// The user sees Dex from now on.
class DexOpened extends DexEvent {
  const DexOpened();
}

/// The user left Dex. Only their edits are kept.
class DexClosed extends DexEvent {
  const DexClosed();
}

/// Loads the saved settings, or drops them while descpy isn't healthy.
class DexSettingsRequested extends DexEvent {
  const DexSettingsRequested();
}

/// The user changed what is set in [changes].
class DexEdited extends DexEvent {
  const DexEdited(this.changes);

  final DexDraft changes;
}

class DexRunRequested extends DexEvent {
  const DexRunRequested();
}
