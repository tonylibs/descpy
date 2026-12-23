import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mix/mix.dart';

/// A tile for each app, of which only the visible ones are built.
class AppGrid extends StatelessWidget {
  const AppGrid({
    required this.apps,
    required this.onOpen,
    required this.iconVersion,
    super.key,
  });

  final List<DeviceApp> apps;

  /// The tiles request their icons whenever it changes. Null shows letters.
  final int? iconVersion;

  /// Null disables the tiles.
  final ValueChanged<DeviceApp>? onOpen;

  @override
  Widget build(BuildContext context) {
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
            iconVersion: iconVersion,
            onPressed: onOpen == null ? null : () => onOpen(app),
          );
        },
      ),
    );
  }
}

class _AppTile extends StatefulWidget {
  const _AppTile({
    required this.app,
    required this.iconVersion,
    required this.onPressed,
    super.key,
  });

  final DeviceApp app;
  final int? iconVersion;
  final VoidCallback? onPressed;

  @override
  State<_AppTile> createState() => _AppTileState();
}

class _AppTileState extends State<_AppTile> {
  @override
  void initState() {
    super.initState();
    _requestIcon();
  }

  @override
  void didUpdateWidget(_AppTile oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.iconVersion != oldWidget.iconVersion) _requestIcon();
  }

  void _requestIcon() {
    if (widget.iconVersion == null) return;
    context.read<AppsBloc>().add(AppIconRequested(widget.app));
  }

  @override
  Widget build(BuildContext context) {
    final app = widget.app;
    final isBusy = context.select((AppsBloc bloc) => bloc.state.isOpening(app));
    final png = context.select(
      (AppsBloc bloc) => bloc.state.icons[app.package],
    );
    return LetterTile(
      name: app.name,
      colorKey: app.package,
      isBusy: isBusy,
      isAsleep: app.isAsleep,
      iconBytes: widget.iconVersion == null ? null : png,
      onPressed: widget.onPressed,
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
