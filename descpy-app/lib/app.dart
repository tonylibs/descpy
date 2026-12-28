import 'dart:math';

import 'package:descpy_app/app_blocs.dart';
import 'package:descpy_app/app_mode.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/presentation/apps_section.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
import 'package:descpy_app/features/audio/presentation/audio_labels.dart';
import 'package:descpy_app/features/audio/presentation/audio_section.dart';
import 'package:descpy_app/features/audio/presentation/bloc/audio_bloc.dart';
import 'package:descpy_app/features/camera/presentation/bloc/camera_bloc.dart';
import 'package:descpy_app/features/camera/presentation/camera_options_section.dart';
import 'package:descpy_app/features/camera/presentation/camera_run_section.dart';
import 'package:descpy_app/features/camera/presentation/camera_unavailable_reason.dart';
import 'package:descpy_app/features/devices/presentation/devices_section.dart';
import 'package:descpy_app/features/dex/presentation/bloc/dex_bloc.dart';
import 'package:descpy_app/features/dex/presentation/dex_options_section.dart';
import 'package:descpy_app/features/dex/presentation/dex_run_section.dart';
import 'package:descpy_app/features/health/presentation/health_shell.dart';
import 'package:descpy_app/features/mirror/presentation/bloc/mirror_bloc.dart';
import 'package:descpy_app/features/mirror/presentation/mirror_options_section.dart';
import 'package:descpy_app/features/mirror/presentation/mirror_run_section.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart'
    show Brightness, Icons, MaterialApp;
import 'package:mix/mix.dart';

class DescpyApp extends StatelessWidget {
  const DescpyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'descpy',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.materialTheme(Brightness.light),
      darkTheme: AppTheme.materialTheme(Brightness.dark),
      // Above the Navigator, so that dialogs and menus get the tokens too.
      builder: (context, navigator) => AppTheme(child: navigator!),
      // Joined here, because features must not import each other.
      home: const AppBlocs(
        child: _ModeOpener(child: HealthShell(slivers: [_HomeBody()])),
      ),
    );
  }
}

/// Tells the bloc of a mode when the user begins and stops to see it.
class _ModeOpener extends StatefulWidget {
  const _ModeOpener({required this.child});

  final Widget child;

  @override
  State<_ModeOpener> createState() => _ModeOpenerState();
}

class _ModeOpenerState extends State<_ModeOpener> {
  AppMode? _opened;

  @override
  void initState() {
    super.initState();
    _update();
  }

  void _update() {
    // Another view replaces the page while the service is down.
    final isServiceDown = context.read<HealthBloc>().state.isServiceDown;
    final next = isServiceDown ? null : context.read<AppModeCubit>().state;
    final last = _opened;
    if (next == last) return;
    _opened = next;
    if (last != null) _close(last);
    if (next != null) _open(next);
  }

  void _open(AppMode mode) {
    switch (mode) {
      case AppMode.mirror:
        context.read<MirrorBloc>().add(const MirrorOpened());
      case AppMode.dex:
        context.read<DexBloc>().add(const DexOpened());
      case AppMode.camera:
        context.read<CameraBloc>().add(const CameraOpened());
      case AppMode.apps:
        context.read<AppsBloc>().add(const AppsOpened());
        context.read<TemplatesBloc>().add(const TemplatesOpened());
      case AppMode.audio:
        context.read<AudioBloc>().add(const AudioOpened());
    }
  }

  void _close(AppMode mode) {
    switch (mode) {
      case AppMode.mirror:
        context.read<MirrorBloc>().add(const MirrorClosed());
      case AppMode.dex:
        context.read<DexBloc>().add(const DexClosed());
      case AppMode.camera:
        context.read<CameraBloc>().add(const CameraClosed());
      case AppMode.apps:
        context.read<AppsBloc>().add(const AppsClosed());
        context.read<TemplatesBloc>().add(const TemplatesClosed());
      case AppMode.audio:
        context.read<AudioBloc>().add(const AudioClosed());
    }
  }

  @override
  Widget build(BuildContext context) {
    return MultiBlocListener(
      listeners: [
        BlocListener<AppModeCubit, AppMode>(listener: (_, _) => _update()),
        BlocListener<HealthBloc, HealthState>(listener: (_, _) => _update()),
      ],
      child: widget.child,
    );
  }
}

/// The page as a sliver, because the apps can be many.
class _HomeBody extends StatelessWidget {
  const _HomeBody();

  @override
  Widget build(BuildContext context) {
    final mode = context.watch<AppModeCubit>().state;
    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            spacing: 24,
            children: [
              _ModeSection(mode: mode),
              const DevicesSection(),
              switch (mode) {
                AppMode.mirror => const MirrorRunSection(),
                AppMode.dex => const DexRunSection(),
                AppMode.camera => const CameraRunSection(),
                // Comes below, as a sliver of its own.
                AppMode.apps => const SizedBox.shrink(),
                AppMode.audio => const AudioSection(),
              },
            ],
          ),
        ),
        if (mode == AppMode.apps) const AppsSection(),
      ],
    );
  }
}

class _ModeSection extends StatelessWidget {
  const _ModeSection({required this.mode});

  static const _maxWidth = 720.0;

  final AppMode mode;

  @override
  Widget build(BuildContext context) {
    final isHealthy = context.select((HealthBloc bloc) => bloc.state.isHealthy);
    if (!isHealthy) return const SizedBox.shrink();
    final device = context.select((DevicesBloc bloc) => bloc.state.target);
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: _maxWidth),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _ModeCards(
            selected: mode,
            unavailableReasons: {
              AppMode.camera: ?cameraUnavailableReason(device),
              AppMode.audio: ?audioUnavailableReason(device),
            },
            onSelect: context.read<AppModeCubit>().select,
          ),
          ...switch (mode) {
            AppMode.mirror => const [
              SizedBox(height: 16),
              MirrorOptionsSection(),
            ],
            AppMode.dex => const [SizedBox(height: 16), DexOptionsSection()],
            AppMode.camera => const [
              SizedBox(height: 16),
              CameraOptionsSection(),
            ],
            // The templates of Apps are part of its section. Audio has no settings.
            AppMode.apps || AppMode.audio => const <Widget>[],
          },
        ],
      ),
    );
  }
}

/// As many equal columns as fit without leaving one card alone in the last row.
@visibleForTesting
int cardColumns({
  required int count,
  required double width,
  required double minCardWidth,
  required double spacing,
}) {
  final fitting = (width + spacing) ~/ (minCardWidth + spacing);
  for (var columns = min(count, fitting); columns > 1; columns--) {
    if (count % columns != 1) return columns;
  }
  return 1;
}

class _ModeCards extends StatelessWidget {
  const _ModeCards({
    required this.selected,
    required this.unavailableReasons,
    required this.onSelect,
  });

  static const _spacing = 8.0;
  static const _minCardWidth = 220.0;

  final AppMode selected;

  /// Why modes can't be selected. Holds only those.
  final Map<AppMode, String> unavailableReasons;
  final ValueChanged<AppMode> onSelect;

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final columns = cardColumns(
          count: AppMode.values.length,
          width: width,
          minCardWidth: _minCardWidth * scale,
          spacing: _spacing,
        );
        return Wrap(
          spacing: _spacing,
          runSpacing: _spacing,
          children: [
            for (final mode in AppMode.values)
              SizedBox(
                key: ValueKey(mode),
                width: (width - (columns - 1) * _spacing) / columns,
                child: SelectableRow(
                  isSelected: mode == selected,
                  onSelect: unavailableReasons.containsKey(mode)
                      ? null
                      : () => onSelect(mode),
                  child: _content(mode),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _content(AppMode mode) {
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              StyledText(
                mode.title,
                style: TextStyler().style($titleText.mix()),
              ),
              StyledText(
                unavailableReasons[mode] ?? mode.description,
                style: TextStyler().style($smallText.mix()).color($textMuted()),
              ),
            ],
          ),
        ),
        const SizedBox(width: 12),
        // Always takes its room, so that choosing doesn't move the text.
        Visibility.maintain(
          visible: mode == selected,
          child: StyledIcon(
            icon: Icons.check,
            style: IconStyler().color($accent()),
          ),
        ),
      ],
    );
  }
}
