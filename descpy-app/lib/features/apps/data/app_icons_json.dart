import 'dart:convert';
import 'dart:typed_data';

import 'package:descpy_app/features/apps/domain/apps_repository.dart';

const _maxIconBytes = 20 * 1024;
const _maxEncodedIconBytes = 4 * ((_maxIconBytes + 2) ~/ 3);

/// The largest answer that a full batch of icons can have.
const maxAppIconsAnswerBytes =
    maxAppIconBatch * (_maxEncodedIconBytes + 265) + 256;

/// The start of every PNG file with a size of 64 by 64 pixels.
const _png64Header = [
  ...[137, 80, 78, 71, 13, 10, 26, 10],
  ...[0, 0, 0, 13, 73, 72, 68, 82],
  ...[0, 0, 0, 64, 0, 0, 0, 64],
];

/// The usable icons of [packages]. Leaves out any other.
Map<String, Uint8List> parseAppIcons(Object? body, List<String> packages) {
  if (body case {'icons': final Map<String, Object?> icons}) {
    return {
      for (final package in packages)
        if (_decodeIcon(icons[package]) case final Uint8List png) package: png,
    };
  }
  throw const FormatException('invalid app icons response');
}

Uint8List? _decodeIcon(Object? icon) {
  if (icon is! String || icon.length > _maxEncodedIconBytes) return null;
  try {
    final png = base64Decode(icon);
    if (png.length > _maxIconBytes || png.length < _png64Header.length) {
      return null;
    }
    for (var i = 0; i < _png64Header.length; i++) {
      if (png[i] != _png64Header[i]) return null;
    }
    return png;
  } on FormatException {
    return null;
  }
}
