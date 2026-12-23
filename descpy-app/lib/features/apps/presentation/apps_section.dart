import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/app_text_field.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/message_box.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/app_icons.dart';
import 'package:descpy_app/features/apps/apps_providers.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/app_grid.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The apps of the chosen device, each of which opens in a window of its own.
///
/// A sliver, so that only the visible tiles are built.
class AppsSection extends ConsumerStatefulWidget {
  const AppsSection({super.key});

  static const _maxWidth = 720.0;
  static const _sleepNote =
      'Apps with a moon are asleep on the phone, and only their package is '
      'known. Opening one wakes it. Refresh then shows its name.';

  @override
  ConsumerState<AppsSection> createState() => _AppsSectionState();
}

class _AppsSectionState extends ConsumerState<AppsSection> {
  var _search = '';

  @override
  Widget build(BuildContext context) {
    final device = ref.watch(shownDeviceProvider);
    final blockedReason = ref.watch(appsBlockedReasonProvider);
    if (device != null && blockedReason == null) {
      ref.watch(appIconCacheProvider(device.serial));
    }
    final shown = ref.watch(shownAppsProvider);
    final filter = ref.watch(appFilterProvider);
    final apps = switch (shown.apps) {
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
                _header(device, canLoad: blockedReason == null, shown: shown),
                const SizedBox(height: 8),
                if (device == null)
                  MessageBox(blockedReason ?? '')
                else ...[
                  if (blockedReason != null) _Status(blockedReason),
                  _controls(filter),
                  _statusLine(filter, apps, isLoading: shown.isLoading),
                  if (apps?.any((app) => app.isAsleep) ?? false)
                    StyledText(AppsSection._sleepNote, style: _Status._style),
                  _failures(device, hasListFailed: shown.hasFailed),
                  const SizedBox(height: 8),
                ],
              ],
            ),
          ),
          if (device != null)
            ..._content(device, filter, apps, canOpen: blockedReason == null),
        ],
      ),
    );
  }

  Widget _header(
    Device? device, {
    required bool canLoad,
    required ShownApps shown,
  }) {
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
          onPressed: device != null && canLoad && !shown.isLoading
              ? () => _load(device)
              : null,
        ),
      ],
    );
  }

  void _load(Device device) =>
      ref.invalidate(deviceAppsProvider(device.serial));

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
            onChanged: ref.read(appFilterProvider.notifier).select,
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
    final opening = ref.watch(appLaunchProvider.select((it) => it.opening));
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
        if (opening.isNotEmpty)
          _Status('Opening ${opening.map((app) => app.name).join(', ')}…'),
      ],
    );
  }

  /// Empty while apps can't be opened, because both failures are reset then.
  Widget _failures(Device device, {required bool hasListFailed}) {
    final failed = ref.watch(appLaunchProvider.select((it) => it.failed));
    return Column(
      children: [
        if (hasListFailed)
          _Failure("Couldn't load the apps.", onRetry: () => _load(device)),
        if (failed != null)
          _Failure(
            "Couldn't open ${failed.name}.",
            onRetry: () => _open(failed),
          ),
      ],
    );
  }

  Future<void> _open(DeviceApp app) =>
      ref.read(appLaunchProvider.notifier).open(app);

  List<Widget> _content(
    Device device,
    AppFilter filter,
    List<DeviceApp>? apps, {
    required bool canOpen,
  }) {
    if (apps == null) {
      final isLoading = ref.watch(
        shownAppsProvider.select((shown) => shown.isLoading),
      );
      return [if (isLoading) const PlaceholderGrid()];
    }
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
        serial: device.serial,
        apps: apps,
        loadIcons:
            canOpen &&
            !ref.watch(shownAppsProvider.select((shown) => shown.isLoading)),
        onOpen: canOpen ? _open : null,
      ),
    ];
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
