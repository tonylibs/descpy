import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import 'support/architecture_rules.dart';

/// Rules that the code still breaks while it moves to blocs. Has to end empty.
const pendingRules = {
  'every file belongs to a layer',
  'domain knows no other layer',
  'data knows no presentation',
  'presentation knows no data',
  'features stay apart',
  'only the wiring uses Riverpod',
  'Riverpod holds no state',
};

/// Reported by the rule for a file of `lib/` with these imports.
typedef Example = ({String rule, String path, List<String> imports});

const invalidExamples = <Example>[
  (
    rule: 'domain knows no other layer',
    path: 'core/domain/device.dart',
    imports: [
      'package:descpy_app/core/application/device_monitor.dart',
      'package:descpy_app/core/data/sidecar_client.dart',
      'package:descpy_app/core/ui/tokens.dart',
      'package:descpy_app/di/dependencies.dart',
      '../data/sidecar_client.dart',
      'package:flutter/foundation.dart',
      'package:http/http.dart',
      'package:flutter_bloc/flutter_bloc.dart',
      'dart:io',
    ],
  ),
  (
    rule: 'application only knows domain',
    path: 'features/apps/application/app_icon_cache.dart',
    imports: [
      'package:descpy_app/features/apps/data/http_apps_repository.dart',
      'package:descpy_app/features/apps/presentation/app_grid.dart',
      'package:flutter/widgets.dart',
    ],
  ),
  (
    rule: 'data knows no presentation',
    path: 'features/mirror/data/http_mirror_repository.dart',
    imports: [
      'package:descpy_app/features/mirror/presentation/mirror_labels.dart',
      'package:descpy_app/app.dart',
      'package:descpy_app/di/dependencies.dart',
    ],
  ),
  (
    rule: 'presentation knows no data',
    path: 'features/mirror/presentation/mirror_run_section.dart',
    imports: [
      'package:descpy_app/features/mirror/data/http_mirror_repository.dart',
      'package:descpy_app/di/dependencies.dart',
      'package:http/http.dart',
      'dart:io',
    ],
  ),
  (
    rule: 'features stay apart',
    path: 'features/dex/presentation/dex_run_section.dart',
    imports: ['package:descpy_app/features/mirror/domain/mirror_settings.dart'],
  ),
  (
    rule: 'features stay apart',
    path: 'core/application/device_monitor.dart',
    imports: ['package:descpy_app/features/apps/domain/device_app.dart'],
  ),
  (
    rule: 'blocs know no other bloc and no widget',
    path: 'features/mirror/presentation/bloc/mirror_bloc.dart',
    imports: [
      'package:descpy_app/core/presentation/devices_bloc.dart',
      'package:descpy_app/app_mode_cubit.dart',
      'package:descpy_app/features/mirror/presentation/mirror_run_section.dart',
      'package:descpy_app/core/ui/launch_bar.dart',
      'package:flutter/widgets.dart',
      'package:mix/mix.dart',
    ],
  ),
  (
    rule: 'widgets only talk to blocs',
    path: 'features/mirror/presentation/mirror_run_section.dart',
    imports: [
      'package:descpy_app/features/mirror/domain/mirror_repository.dart',
      'package:descpy_app/core/application/health_monitor.dart',
      'package:descpy_app/core/domain/sidecar.dart',
    ],
  ),
  (
    rule: 'only the wiring uses Riverpod',
    path: 'features/mirror/presentation/mirror_run_section.dart',
    imports: [
      'package:flutter_riverpod/flutter_riverpod.dart',
      'package:riverpod/riverpod.dart',
    ],
  ),
  (
    rule: 'only the wiring uses Riverpod',
    path: 'app.dart',
    imports: ['package:flutter_riverpod/flutter_riverpod.dart'],
  ),
];

const validExamples = <(String, List<String>)>[
  (
    'core/domain/device.dart',
    [
      'dart:async',
      'dart:typed_data',
      'package:equatable/equatable.dart',
      'package:descpy_app/core/domain/health_report.dart',
    ],
  ),
  (
    'features/mirror/data/http_mirror_repository.dart',
    [
      'dart:io',
      'package:http/http.dart',
      'package:descpy_app/core/data/sidecar_client.dart',
      'package:descpy_app/features/mirror/domain/mirror_repository.dart',
    ],
  ),
  (
    'features/mirror/presentation/bloc/mirror_bloc.dart',
    [
      'mirror_event.dart',
      'package:bloc_concurrency/bloc_concurrency.dart',
      'package:descpy_app/core/application/health_monitor.dart',
      'package:descpy_app/core/presentation/launch_status.dart',
      'package:descpy_app/features/mirror/domain/mirror_repository.dart',
      'package:flutter_bloc/flutter_bloc.dart',
    ],
  ),
  (
    'app.dart',
    [
      'package:descpy_app/app_blocs.dart',
      'package:descpy_app/features/dex/presentation/dex_run_section.dart',
      'package:descpy_app/features/mirror/presentation/mirror_run_section.dart',
    ],
  ),
  (
    'di/dependencies.dart',
    [
      'package:descpy_app/features/mirror/data/http_mirror_repository.dart',
      'package:flutter_riverpod/flutter_riverpod.dart',
    ],
  ),
];

void main() {
  final files = {
    for (final entity in Directory('lib').listSync(recursive: true))
      if (entity is File && entity.path.endsWith('.dart'))
        entity.path.replaceAll(r'\', '/').substring('lib/'.length): entity
            .readAsStringSync(),
  };

  group('lib/', () {
    for (final MapEntry(key: name, value: check) in architectureRules.entries) {
      test(name, () {
        expect(files, isNotEmpty);
        final violations = [
          for (final MapEntry(key: path, value: source) in files.entries)
            ...check(path, source),
        ];
        if (pendingRules.contains(name)) {
          expect(violations, isNotEmpty, reason: 'no longer pending: $name');
        } else {
          expect(violations, isEmpty);
        }
      });
    }
  });

  group('finds', () {
    for (final (:rule, :path, :imports) in invalidExamples) {
      for (final import in imports) {
        test('$rule: $path imports $import', () {
          final found = architectureRules[rule]!(path, "import '$import';\n");
          expect(found.single, startsWith('$path imports '));
        });
      }
    }

    test('a file outside the layers', () {
      final check = architectureRules['every file belongs to a layer']!;
      for (final path in [
        'core/api/device.dart',
        'core/device.dart',
        'features/apps/app_grid.dart',
        'widgets/domain/a.dart',
      ]) {
        expect(check(path, ''), hasLength(1), reason: path);
      }
    });

    test('providers that hold state', () {
      final check = architectureRules['Riverpod holds no state']!;
      for (final provider in [
        'NotifierProvider',
        'AsyncNotifierProvider',
        'StreamNotifierProvider',
        'FutureProvider.autoDispose',
        'StreamProvider',
        'StateProvider',
      ]) {
        final source = 'final aProvider = $provider<int>((ref) => 1);';
        expect(check('di/a.dart', source), hasLength(1), reason: provider);
      }
      expect(check('di/a.dart', 'final a = Provider<int>((_) => 1);'), isEmpty);
    });
  });

  test('allows what the layers are for', () {
    for (final (path, imports) in validExamples) {
      final source = [for (final import in imports) "import '$import';"];
      for (final MapEntry(key: name, value: check)
          in architectureRules.entries) {
        expect(check(path, source.join('\n')), isEmpty, reason: '$name: $path');
      }
    }
  });
}
