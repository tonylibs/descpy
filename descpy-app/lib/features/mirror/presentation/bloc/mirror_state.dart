part of 'mirror_bloc.dart';

class MirrorState extends Equatable {
  const MirrorState({
    this.target = const RunTarget(),
    this.settingsStatus = LoadStatus.none,
    this.saved,
    this.draft = const MirrorDraft(),
    this.displaysStatus = LoadStatus.none,
    this.displays = const [DeviceDisplay.main],
    this.launch,
  });

  /// Where Mirror can run. Nowhere while the mode is closed.
  final RunTarget target;

  final LoadStatus settingsStatus;

  /// The last-used settings. Null unless they are loaded.
  final MirrorSettings? saved;

  /// The edits of the user, kept while the app runs.
  final MirrorDraft draft;

  final LoadStatus displaysStatus;

  /// The screens to choose from. Kept while they are loaded again.
  final List<DeviceDisplay> displays;

  /// The last launch on the target device.
  final LaunchStatus? launch;

  /// What to show and run with. Null until the saved settings are loaded.
  MirrorSettings? get settings => switch (saved) {
    final saved? => draft.applyTo(saved).onOneOf(displays),
    null => null,
  };

  MirrorState copyWith({
    RunTarget? target,
    LoadStatus? settingsStatus,
    MirrorSettings? Function()? saved,
    MirrorDraft? draft,
    LoadStatus? displaysStatus,
    List<DeviceDisplay>? displays,
    LaunchStatus? Function()? launch,
  }) => MirrorState(
    target: target ?? this.target,
    settingsStatus: settingsStatus ?? this.settingsStatus,
    saved: saved == null ? this.saved : saved(),
    draft: draft ?? this.draft,
    displaysStatus: displaysStatus ?? this.displaysStatus,
    displays: displays ?? this.displays,
    launch: launch == null ? this.launch : launch(),
  );

  @override
  List<Object?> get props => [
    target,
    settingsStatus,
    saved,
    draft,
    displaysStatus,
    displays,
    launch,
  ];
}
