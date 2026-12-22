import 'package:descpy_app/core/api/device_app.dart';
import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/apps_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

/// A tile for each app, of which only the visible ones are built.
class AppGrid extends ConsumerWidget {
  const AppGrid({required this.apps, required this.onOpen, super.key});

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
          return LetterTile(
            key: ValueKey(app.package),
            name: app.name,
            colorKey: app.package,
            isBusy: launches.isOpening(app),
            isAsleep: app.isAsleep,
            onPressed: onOpen == null ? null : () => onOpen(app),
          );
        },
      ),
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
