/// The import rules of `ARCHITECTURE.md`, as functions of a file's path in `lib/`
/// and its source, so that they can be tried on invalid examples.
library;

/// Checks one file. [path] is relative to `lib/`, with forward slashes.
typedef ArchitectureRule = Iterable<String> Function(
  String path,
  String source,
);

const architectureRules = <String, ArchitectureRule>{
  'every file belongs to a layer': _belongsToLayer,
  'domain knows no other layer': _domainPointsInward,
  'application only knows domain': _applicationPointsInward,
  'data knows no presentation': _dataPointsInward,
  'presentation knows no data': _presentationPointsInward,
  'features stay apart': _keepsFeaturesApart,
  'blocs know no other bloc and no widget': _keepsBlocsIndependent,
  'widgets only talk to blocs': _keepsWidgetsOnBlocs,
  'only the wiring uses Riverpod': _keepsRiverpodInWiring,
  'Riverpod holds no state': _keepsStateOutOfRiverpod,
};

enum _Layer { domain, application, data, presentation, wiring }

const _package = 'package:descpy_app/';
const _pureDart = {
  'dart:async',
  'dart:collection',
  'dart:convert',
  'dart:core',
  'dart:math',
  'dart:typed_data',
};
const _widgetPackages = {'flutter', 'material_ui', 'mix', 'naked_ui', 'remix'};

/// Null if the file is in no layer.
_Layer? _layerOf(String path) {
  final parts = path.split('/');
  if (parts case ['di', ...] || ['main.dart'] || ['app_blocs.dart']) {
    return _Layer.wiring;
  }
  // The page that joins the features.
  if (parts.length == 1) return _Layer.presentation;
  final name = switch (parts) {
    ['core', final layer, _, ...] => layer,
    ['features', _, final layer, _, ...] => layer,
    _ => null,
  };
  return switch (name) {
    'domain' => _Layer.domain,
    'application' => _Layer.application,
    'data' => _Layer.data,
    'presentation' || 'ui' => _Layer.presentation,
    _ => null,
  };
}

/// Every imported, exported or included URI, and app files as paths in `lib/`.
Iterable<String> _importsOf(String path, String source) sync* {
  final directive = RegExp(
    r'''^\s*(?:import|export|part)\s+['"]([^'"]+)['"]''',
    multiLine: true,
  );
  for (final match in directive.allMatches(source)) {
    final uri = match.group(1)!;
    if (uri.startsWith(_package)) {
      yield uri.substring(_package.length);
    } else if (uri.contains(':')) {
      yield uri;
    } else {
      yield Uri.parse(path).resolve(uri).path;
    }
  }
}

bool _isAppFile(String import) => !import.contains(':');

String? _featureOf(String path) => switch (path.split('/')) {
  ['features', final feature, ...] => feature,
  _ => null,
};

bool _isBlocFile(String path) =>
    path.endsWith('_bloc.dart') || path.endsWith('_cubit.dart');

/// Whether this is a bloc or a part of one.
bool _isPartOfBloc(String path) =>
    _isBlocFile(path) ||
    path.contains('/bloc/') &&
        (path.endsWith('_event.dart') || path.endsWith('_state.dart'));

Iterable<String> _belongsToLayer(String path, String source) => [
  if (_layerOf(path) == null) '$path is in no layer',
];

Iterable<String> _domainPointsInward(String path, String source) =>
    _pointsInward(_Layer.domain, path, source);

Iterable<String> _applicationPointsInward(String path, String source) =>
    _pointsInward(_Layer.application, path, source);

Iterable<String> _dataPointsInward(String path, String source) =>
    _pointsInward(_Layer.data, path, source);

Iterable<String> _presentationPointsInward(String path, String source) =>
    _pointsInward(_Layer.presentation, path, source);

Iterable<String> _pointsInward(_Layer layer, String path, String source) sync* {
  if (_layerOf(path) != layer) return;
  final innerLayers = switch (layer) {
    _Layer.domain => {_Layer.domain},
    _Layer.application => {_Layer.domain, _Layer.application},
    _Layer.data => {_Layer.domain, _Layer.application, _Layer.data},
    _ => {_Layer.domain, _Layer.application, _Layer.presentation},
  };
  final isInner = layer == _Layer.domain || layer == _Layer.application;
  for (final import in _importsOf(path, source)) {
    final isAllowed = switch (import) {
      _ when _isAppFile(import) =>
        innerLayers.contains(_layerOf(import)) ||
            path == 'app.dart' && import == 'app_blocs.dart',
      _ when isInner =>
        _pureDart.contains(import) || import.startsWith('package:equatable/'),
      'dart:io' => layer == _Layer.data,
      _ when import.startsWith('package:http/') => layer == _Layer.data,
      _ => true,
    };
    if (!isAllowed) yield '$path imports $import';
  }
}

Iterable<String> _keepsFeaturesApart(String path, String source) sync* {
  final feature = _featureOf(path);
  if (feature == null && !path.startsWith('core/')) return;
  for (final import in _importsOf(path, source)) {
    final other = _featureOf(import);
    if (other != null && other != feature) yield '$path imports $import';
  }
}

Iterable<String> _keepsBlocsIndependent(String path, String source) sync* {
  if (!_isPartOfBloc(path)) return;
  for (final import in _importsOf(path, source)) {
    final package = RegExp('^package:([^/]+)/').firstMatch(import)?.group(1);
    final isWidget =
        _widgetPackages.contains(package) ||
        _isAppFile(import) &&
            _layerOf(import) == _Layer.presentation &&
            !_isPartOfBloc(import) &&
            // Values that blocs and widgets share.
            !import.endsWith('_status.dart');
    final isBloc = _isAppFile(import) && _isBlocFile(import);
    if (isBloc || isWidget) yield '$path imports $import';
  }
}

Iterable<String> _keepsWidgetsOnBlocs(String path, String source) sync* {
  if (_layerOf(path) != _Layer.presentation || _isPartOfBloc(path)) return;
  for (final import in _importsOf(path, source).where(_isAppFile)) {
    final isService =
        _layerOf(import) == _Layer.application ||
        import.endsWith('_repository.dart') ||
        import == 'core/domain/sidecar.dart';
    if (isService) yield '$path imports $import';
  }
}

Iterable<String> _keepsRiverpodInWiring(String path, String source) => [
  if (_layerOf(path) != _Layer.wiring)
    for (final import in _importsOf(path, source))
      if (RegExp('^package:[a-z_]*riverpod').hasMatch(import))
        '$path imports $import',
];

Iterable<String> _keepsStateOutOfRiverpod(String path, String source) => [
  for (final match in RegExp(
    r'\b(?!WidgetState)\w*(?:Notifier|Future|Stream|State)Provider\b',
  ).allMatches(source))
    '$path uses ${match.group(0)}',
];
