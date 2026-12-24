import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';

/// Why no app can be opened or loaded now, for the user. Null when it is possible.
String? appsBlockedReason(AppsState state) {
  if (state.canOpen) return null;
  if (!state.target.canMirror) return 'descpy has to be ready first.';
  if (state.target.mustSelect) return 'Select a device to see its apps.';
  final shown = state.shownDevice;
  return shown == null
      ? 'A ready device is needed.'
      : "${shown.name} isn't connected.";
}
