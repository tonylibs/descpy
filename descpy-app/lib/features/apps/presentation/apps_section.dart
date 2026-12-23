import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/app_text_field.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/message_box.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/domain/app_filter.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/app_filter_labels.dart';
import 'package:descpy_app/features/apps/presentation/app_grid.dart';
import 'package:descpy_app/features/apps/presentation/apps_blocked_reason.dart';
import 'package:descpy_app/features/apps/presentation/bloc/app_filter_cubit.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The apps of the chosen device, each of which opens in a window of its own.
///
/// A sliver, so that only the visible tiles are built.
class AppsSection extends StatefulWidget {
  const AppsSection({super.key});

  static const _maxWidth = 720.0;
  static const _sleepNote =
      'Apps with a moon are asleep on the phone, and only their package is '
      'known. Opening one wakes it. Refresh then shows its name.';

  @override
  State<AppsSection> createState() => _AppsSectionState();
}

class _AppsSectionState extends State<AppsSection> {
  var _search = '';

  @override
  Widget build(BuildContext context) {
    // Not the whole state, which also changes with every icon and opened app.
    final device = context.select((AppsBloc bloc) => bloc.state.shownDevice);
    final blockedReason = context.select(
      (AppsBloc bloc) => appsBlockedReason(bloc.state),
    );
    final listStatus = context.select((AppsBloc bloc) => bloc.state.listStatus);
    final shownApps = context.select((AppsBloc bloc) => bloc.state.apps);
    final iconVersion = context.select(
      (AppsBloc bloc) => bloc.state.iconVersion,
    );
    final filter = context.watch<AppFilterCubit>().state;
    final canOpen = blockedReason == null;
    final isLoading = listStatus == LoadStatus.loading;
    final apps = switch (shownApps) {
      final apps? => matchingApps(apps, filter: filter, search: _search),
      null => null,
    };

    return SliverConstrainedCrossAxis(
      maxExtent: AppsSection._maxWidth,
      sliver: SliverMainAxisGroup(
        slivers: [
          SliverToBoxAdapter(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _header(device, canRefresh: canOpen && !isLoading),
                const SizedBox(height: 8),
                if (device == null)
                  MessageBox(blockedReason ?? '')
                else ...[
                  if (blockedReason != null) _Status(blockedReason),
                  _controls(filter),
                  _statusLine(filter, apps, isLoading: isLoading),
                  if (apps?.any((app) => app.isAsleep) ?? false)
                    StyledText(AppsSection._sleepNote, style: _Status._style),
                  _Failures(
                    hasListFailed: listStatus == LoadStatus.failed,
                    onRefresh: _refresh,
                    onOpen: _open,
                  ),
                  const SizedBox(height: 8),
                ],
              ],
            ),
          ),
          if (device != null)
            ..._content(
              device,
              filter,
              apps,
              isLoading: isLoading,
              canOpen: canOpen,
              iconVersion: canOpen && !isLoading ? iconVersion : null,
            ),
        ],
      ),
    );
  }

  Widget _header(Device? device, {required bool canRefresh}) {
    return Row(
      children: [
        Expanded(
          child: Semantics(
            header: true,
            child: StyledText(
              device == null ? 'Apps' : 'Apps · ${device.name}',
              style: TextStyler().style($headingText.mix()),
            ),
          ),
        ),
        AppIconButton(
          icon: Icons.refresh,
          tooltip: 'Refresh apps',
          onPressed: device != null && canRefresh ? _refresh : null,
        ),
      ],
    );
  }

  void _refresh() => context.read<AppsBloc>().add(const AppsRefreshRequested());

  void _open(DeviceApp app) =>
      context.read<AppsBloc>().add(AppOpenRequested(app));

  Widget _controls(AppFilter filter) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 8),
        AppTextField(
          label: 'Search apps',
          icon: Icons.search,
          onChanged: (text) => setState(() => _search = text),
        ),
        const SizedBox(height: 8),
        LabeledField(
          label: 'Show',
          child: ChoiceGroup<AppFilter>(
            label: 'Show',
            choices: {
              for (final filter in AppFilter.values) filter: filter.label,
            },
            value: filter,
            onChanged: context.read<AppFilterCubit>().select,
          ),
        ),
      ],
    );
  }

  /// What is shown and what is going on, in one place that is always there, so
  /// that the tiles don't move when something starts or ends.
  Widget _statusLine(
    AppFilter filter,
    List<DeviceApp>? apps, {
    required bool isLoading,
  }) {
    return Wrap(
      spacing: 16,
      children: [
        if (apps != null)
          Semantics(
            liveRegion: true,
            child: StyledText(
              '${filter.title} (${apps.length})',
              style: TextStyler().style($labelText.mix()),
            ),
          ),
        if (isLoading) const _Status('Loading apps…'),
        const _Opening(),
      ],
    );
  }

  List<Widget> _content(
    Device device,
    AppFilter filter,
    List<DeviceApp>? apps, {
    required bool isLoading,
    required bool canOpen,
    required int? iconVersion,
  }) {
    if (apps == null) return [if (isLoading) const PlaceholderGrid()];
    if (apps.isEmpty) {
      return [
        SliverToBoxAdapter(
          child: MessageBox(
            _search.trim().isEmpty
                ? '${device.name} has no ${filter.noun}.'
                : 'No apps match',
          ),
        ),
      ];
    }
    return [
      AppGrid(
        apps: apps,
        iconVersion: iconVersion,
        onOpen: canOpen ? _open : null,
      ),
    ];
  }
}

/// The apps that are opening, if any.
class _Opening extends StatelessWidget {
  const _Opening();

  @override
  Widget build(BuildContext context) {
    final opening = context.select((AppsBloc bloc) => bloc.state.opening);
    if (opening.isEmpty) return const SizedBox.shrink();
    return _Status('Opening ${opening.map((app) => app.name).join(', ')}…');
  }
}

/// Empty while apps can't be opened, because both failures are reset then.
class _Failures extends StatelessWidget {
  const _Failures({
    required this.hasListFailed,
    required this.onRefresh,
    required this.onOpen,
  });

  final bool hasListFailed;
  final VoidCallback onRefresh;
  final ValueChanged<DeviceApp> onOpen;

  @override
  Widget build(BuildContext context) {
    final failed = context.select((AppsBloc bloc) => bloc.state.failed);
    return Column(
      children: [
        if (hasListFailed)
          _Failure("Couldn't load the apps.", onRetry: onRefresh),
        if (failed != null)
          _Failure(
            "Couldn't open ${failed.name}.",
            onRetry: () => onOpen(failed),
          ),
      ],
    );
  }
}

/// A short text that screen readers announce when it appears or changes.
class _Status extends StatelessWidget {
  const _Status(this.text);

  static final _style = TextStyler().style($bodyText.mix()).color($textMuted());

  final String text;

  @override
  Widget build(BuildContext context) =>
      Semantics(liveRegion: true, child: StyledText(text, style: _style));
}

/// What went wrong, with a way to try again.
class _Failure extends StatelessWidget {
  const _Failure(this.text, {required this.onRetry});

  static final _style = TextStyler().style($bodyText.mix()).color($danger());

  final String text;

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: SizedBox(
        width: double.infinity,
        child: Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 16,
          runSpacing: 8,
          children: [
            Semantics(liveRegion: true, child: StyledText(text, style: _style)),
            AppButton(
              label: 'Retry',
              style: outlinedButtonStyle($accent),
              onPressed: onRetry,
            ),
          ],
        ),
      ),
    );
  }
}
