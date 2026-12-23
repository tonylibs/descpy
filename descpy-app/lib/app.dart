import 'dart:math';

import 'package:descpy_app/app_blocs.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/presentation/apps_section.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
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
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart'
    show Brightness, Icons, MaterialApp;
import 'package:mix/mix.dart';

/// The built-in modes of descpy.
enum AppMode {
  mirror('Mirror', 'Show and control a screen of your phone.'),
  dex('Dex', 'Use your phone as a desktop, on a new screen.'),
  camera('Camera', 'Show what the camera of your phone sees.'),
  apps('Apps', 'Open apps of your phone, each in its own window.');

  const AppMode(this.title, this.description);

  final String title;
  final String description;
}

final appModeProvider = NotifierProvider<AppModeNotifier, AppMode>(
  AppModeNotifier.new,
);

class AppModeNotifier extends Notifier<AppMode> {
  @override
  AppMode build() => AppMode.mirror;

  void select(AppMode mode) => state = mode;
}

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
      home: const AppBlocs(child: HealthShell(slivers: [_HomeBody()])),
    );
  }
}

/// The page as a sliver, because the apps can be many.
class _HomeBody extends ConsumerStatefulWidget {
  const _HomeBody();

  @override
  ConsumerState<_HomeBody> createState() => _HomeBodyState();
}

class _HomeBodyState extends ConsumerState<_HomeBody> {
  @override
  void initState() {
    super.initState();
    _open(ref.read(appModeProvider));
  }

  void _open(AppMode mode) => switch (mode) {
    AppMode.mirror => context.read<MirrorBloc>().add(const MirrorOpened()),
    AppMode.dex => context.read<DexBloc>().add(const DexOpened()),
    AppMode.camera => context.read<CameraBloc>().add(const CameraOpened()),
    AppMode.apps => context.read<AppsBloc>().add(const AppsOpened()),
  };

  void _close(AppMode mode) => switch (mode) {
    AppMode.mirror => context.read<MirrorBloc>().add(const MirrorClosed()),
    AppMode.dex => context.read<DexBloc>().add(const DexClosed()),
    AppMode.camera => context.read<CameraBloc>().add(const CameraClosed()),
    AppMode.apps => context.read<AppsBloc>().add(const AppsClosed()),
  };

  @override
  Widget build(BuildContext context) {
    ref.listen(appModeProvider, (last, next) {
      if (last != null) _close(last);
      _open(next);
    });
    final mode = ref.watch(appModeProvider);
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
              },
            ],
          ),
        ),
        if (mode == AppMode.apps) const AppsSection(),
      ],
    );
  }
}

class _ModeSection extends ConsumerWidget {
  const _ModeSection({required this.mode});

  static const _maxWidth = 720.0;

  final AppMode mode;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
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
            cameraUnavailableReason: cameraUnavailableReason(device),
            onSelect: ref.read(appModeProvider.notifier).select,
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
            // Apps open with fixed settings.
            AppMode.apps => const <Widget>[],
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
    required this.cameraUnavailableReason,
    required this.onSelect,
  });

  static const _spacing = 8.0;
  static const _minCardWidth = 220.0;

  final AppMode selected;

  /// Null when Camera can be selected.
  final String? cameraUnavailableReason;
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
                  onSelect: _unavailableReason(mode) == null
                      ? () => onSelect(mode)
                      : null,
                  child: _content(mode),
                ),
              ),
          ],
        );
      },
    );
  }

  String? _unavailableReason(AppMode mode) =>
      mode == AppMode.camera ? cameraUnavailableReason : null;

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
                _unavailableReason(mode) ?? mode.description,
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
