part of 'dex_bloc.dart';

class DexState extends Equatable {
  const DexState({
    this.target = const RunTarget(),
    this.settingsStatus = LoadStatus.none,
    this.saved,
    this.draft = const DexDraft(),
    this.launch,
  });

  /// Where Dex can run. Nowhere while the mode is closed.
  final RunTarget target;

  final LoadStatus settingsStatus;

  /// The last-used settings. Null unless they are loaded.
  final DexSettings? saved;

  /// The edits of the user, kept while the app runs.
  final DexDraft draft;

  /// The last launch on the target device.
  final LaunchStatus? launch;

  /// What to show and run with. Null until the saved settings are loaded.
  DexSettings? get settings => switch (saved) {
    final saved? => draft.applyTo(saved),
    null => null,
  };

  DexState copyWith({
    RunTarget? target,
    LoadStatus? settingsStatus,
    DexSettings? Function()? saved,
    DexDraft? draft,
    LaunchStatus? Function()? launch,
  }) => DexState(
    target: target ?? this.target,
    settingsStatus: settingsStatus ?? this.settingsStatus,
    saved: saved == null ? this.saved : saved(),
    draft: draft ?? this.draft,
    launch: launch == null ? this.launch : launch(),
  );

  @override
  List<Object?> get props => [target, settingsStatus, saved, draft, launch];
}
