import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/camera/camera_options_section.dart';
import 'package:descpy_app/features/camera/camera_providers.dart';
import 'package:descpy_app/features/camera/camera_run_section.dart';
import 'package:descpy_app/features/devices/devices_section.dart';
import 'package:descpy_app/features/dex/dex_options_section.dart';
import 'package:descpy_app/features/dex/dex_run_section.dart';
import 'package:descpy_app/features/health/health_shell.dart';
import 'package:descpy_app/features/mirror/mirror_options_section.dart';
import 'package:descpy_app/features/mirror/mirror_run_section.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart'
    show Brightness, Icons, MaterialApp;
import 'package:mix/mix.dart';

/// The built-in modes of descpy.
enum AppMode {
  mirror('Mirror', 'Show and control a screen of your phone.'),
  dex('Dex', 'Use your phone as a desktop, on a new screen.'),
  camera('Camera', 'Show what the camera of your phone sees.');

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
      home: const HealthShell(child: _HomeBody()),
    );
  }
}

class _HomeBody extends ConsumerWidget {
  const _HomeBody();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(appModeProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 24,
      children: [
        _ModeSection(mode: mode),
        const DevicesSection(),
        switch (mode) {
          AppMode.mirror => const MirrorRunSection(),
          AppMode.dex => const DexRunSection(),
          AppMode.camera => const CameraRunSection(),
        },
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
    if (!ref.watch(isHealthyProvider)) return const SizedBox.shrink();
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: _maxWidth),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _ModeCards(
            selected: mode,
            cameraUnavailableReason: ref.watch(cameraUnavailableReasonProvider),
            onSelect: ref.read(appModeProvider.notifier).select,
          ),
          const SizedBox(height: 16),
          switch (mode) {
            AppMode.mirror => const MirrorOptionsSection(),
            AppMode.dex => const DexOptionsSection(),
            AppMode.camera => const CameraOptionsSection(),
          },
        ],
      ),
    );
  }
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
        // All or none, so that no card is alone in a second row.
        final count = AppMode.values.length;
        final cardWidth = (width - (count - 1) * _spacing) / count;
        final fitsAll = cardWidth >= _minCardWidth * scale;
        return Wrap(
          spacing: _spacing,
          runSpacing: _spacing,
          children: [
            for (final mode in AppMode.values)
              SizedBox(
                key: ValueKey(mode),
                width: fitsAll ? cardWidth : width,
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
