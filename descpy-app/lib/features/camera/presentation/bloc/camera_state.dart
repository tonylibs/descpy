part of 'camera_bloc.dart';

class CameraState extends Equatable {
  const CameraState({
    this.target = const RunTarget(),
    this.settingsStatus = LoadStatus.none,
    this.saved,
    this.draft = const CameraDraft(),
    this.launch,
  });

  /// Where Camera can run. Nowhere while the mode is closed.
  final RunTarget target;

  final LoadStatus settingsStatus;

  /// The last-used settings. Null unless they are loaded.
  final CameraSettings? saved;

  /// The edits of the user, kept while the app runs.
  final CameraDraft draft;

  /// The last launch on the target device.
  final LaunchStatus? launch;

  /// What to show and run with. Null until the saved settings are loaded.
  CameraSettings? get settings => switch (saved) {
    final saved? => draft.applyTo(saved),
    null => null,
  };

  CameraState copyWith({
    RunTarget? target,
    LoadStatus? settingsStatus,
    CameraSettings? Function()? saved,
    CameraDraft? draft,
    LaunchStatus? Function()? launch,
  }) => CameraState(
    target: target ?? this.target,
    settingsStatus: settingsStatus ?? this.settingsStatus,
    saved: saved == null ? this.saved : saved(),
    draft: draft ?? this.draft,
    launch: launch == null ? this.launch : launch(),
  );

  @override
  List<Object?> get props => [target, settingsStatus, saved, draft, launch];
}
