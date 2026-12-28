import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter_riverpod/misc.dart' show Override;

import 'fake_sidecar_api.dart';

/// Replaces every repository with [api], so that one fake answers for the whole
/// sidecar.
List<Override> repositoriesFrom(FakeSidecarApi api) => [
  healthRepositoryProvider.overrideWithValue(api),
  devicesRepositoryProvider.overrideWithValue(api),
  mirrorRepositoryProvider.overrideWithValue(api),
  dexRepositoryProvider.overrideWithValue(api),
  cameraRepositoryProvider.overrideWithValue(api),
  appsRepositoryProvider.overrideWithValue(api),
  templatesRepositoryProvider.overrideWithValue(api),
  audioRepositoryProvider.overrideWithValue(api),
];
