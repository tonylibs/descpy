import 'package:descpy_app/core/ui/app_popup.dart';
import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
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
  final void Function(DeviceApp app, AppTemplate template)? onOpen;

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
            onOpen: onOpen == null ? null : (template) => onOpen(app, template),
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
    required this.onOpen,
    super.key,
  });

  final DeviceApp app;
  final int? iconVersion;
  final ValueChanged<AppTemplate>? onOpen;

  @override
  State<_AppTile> createState() => _AppTileState();
}

class _AppTileState extends State<_AppTile> {
  static const _menuWidth = 240.0;

  final _menu = MenuController();
  final _menuAnchor = GlobalKey();
  final _focusNode = FocusNode(debugLabel: 'App tile');

  /// Where in the tile the menu was asked for.
  var _menuPosition = Offset.zero;

  @override
  void initState() {
    super.initState();
    _requestIcon();
  }

  @override
  void dispose() {
    _focusNode.dispose();
    super.dispose();
  }

  @override
  void didUpdateWidget(_AppTile oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.iconVersion != oldWidget.iconVersion) _requestIcon();
    // Its choices would do nothing.
    if (widget.onOpen == null && _menu.isOpen) _menu.close();
  }

  void _requestIcon() {
    if (widget.iconVersion == null) return;
    context.read<AppsBloc>().add(AppIconRequested(widget.app));
  }

  void _openMenu(Offset position) {
    setState(() => _menuPosition = position);
    // The menu is placed where its anchor was in the last frame.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && widget.onOpen != null) _menu.open();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      fit: StackFit.expand,
      children: [
        Positioned(
          left: _menuPosition.dx,
          top: _menuPosition.dy,
          child: SizedBox.shrink(key: _menuAnchor),
        ),
        AppPopup(
          controller: _menu,
          width: _menuWidth,
          anchorKey: _menuAnchor,
          triggerFocusNode: _focusNode,
          contentBuilder: (_) => _TemplateMenu(
            onChoose: (template) {
              _menu.close();
              widget.onOpen?.call(template);
            },
          ),
          child: _tile(context),
        ),
      ],
    );
  }

  Widget _tile(BuildContext context) {
    final app = widget.app;
    final onOpen = widget.onOpen;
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
      focusNode: _focusNode,
      onMenu: _openMenu,
      onPressed: onOpen == null
          ? null
          : () => onOpen(context.read<TemplatesBloc>().state.list.selected),
    );
  }
}

/// All templates, to open one app with one of them just this time.
class _TemplateMenu extends StatelessWidget {
  const _TemplateMenu({required this.onChoose});

  static final _titleStyle = TextStyler()
      .style($labelText.mix())
      .color($textMuted());

  final ValueChanged<AppTemplate> onChoose;

  @override
  Widget build(BuildContext context) {
    final templates = context.select(
      (TemplatesBloc bloc) => bloc.state.list.templates,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 4,
      children: [
        Padding(
          padding: const EdgeInsets.all(8),
          child: StyledText('Open with…', style: _titleStyle),
        ),
        for (final template in templates)
          PopupChoice(
            key: ValueKey(template.id),
            label: template.name,
            onSelect: () => onChoose(template),
          ),
      ],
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
