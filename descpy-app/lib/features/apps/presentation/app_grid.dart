import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/app_icons.dart';
import 'package:descpy_app/features/apps/apps_providers.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

/// A tile for each app, of which only the visible ones are built.
class AppGrid extends ConsumerWidget {
  const AppGrid({
    required this.serial,
    required this.apps,
    required this.onOpen,
    required this.loadIcons,
    super.key,
  });

  final String serial;
  final bool loadIcons;

  final List<DeviceApp> apps;

  /// Null disables the tiles.
  final ValueChanged<DeviceApp>? onOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final launches = ref.watch(appLaunchProvider);
    final onOpen = this.onOpen;
    return SliverGrid(
      gridDelegate: _gridDelegate(context),
      delegate: SliverChildBuilderDelegate(
        childCount: apps.length,
        // Keeps a tile's state, such as keyboard focus, when others change.
        findChildIndexCallback: (key) {
          final index = apps.indexWhere((app) => ValueKey(app.package) == key);
          return index < 0 ? null : index;
        },
        (context, index) {
          final app = apps[index];
          return _AppTile(
            key: ValueKey(app.package),
            app: app,
            serial: serial,
            loadIcon: loadIcons && !app.isAsleep,
            isBusy: launches.isOpening(app),
            onPressed: onOpen == null ? null : () => onOpen(app),
          );
        },
      ),
    );
  }
}

class _AppTile extends ConsumerWidget {
  const _AppTile({
    required this.app,
    required this.serial,
    required this.loadIcon,
    required this.isBusy,
    required this.onPressed,
    super.key,
  });

  final DeviceApp app;
  final String serial;
  final bool loadIcon;
  final bool isBusy;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final png = loadIcon
        ? ref
              .watch(appIconProvider((serial: serial, package: app.package)))
              .asData
              ?.value
        : null;
    return LetterTile(
      name: app.name,
      colorKey: app.package,
      isBusy: isBusy,
      isAsleep: app.isAsleep,
      iconBytes: png,
      onPressed: onPressed,
    );
  }
}

/// Shown until the apps of a device have loaded for the first time.
class PlaceholderGrid extends StatelessWidget {
  const PlaceholderGrid({super.key});

  static const _tileCount = 12;

  static final _style = BoxStyler()
      .margin(.all($spaceSmall()))
      .borderRadius(.circular(12))
      .color($text().withValues(alpha: 0.06));

  @override
  Widget build(BuildContext context) {
    return SliverGrid(
      gridDelegate: _gridDelegate(context),
      delegate: SliverChildBuilderDelegate(
        childCount: _tileCount,
        (context, _) => Box(style: _style),
      ),
    );
  }
}

const _maxTileWidth = 112.0;

SliverGridDelegate _gridDelegate(BuildContext context) =>
    SliverGridDelegateWithMaxCrossAxisExtent(
      maxCrossAxisExtent: MediaQuery.textScalerOf(context).scale(_maxTileWidth),
      mainAxisExtent: LetterTile.heightOf(context),
      mainAxisSpacing: 8,
      crossAxisSpacing: 8,
    );
