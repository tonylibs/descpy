import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/data/http_devices_repository.dart';
import 'package:descpy_app/core/data/http_health_repository.dart';
import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/devices_repository.dart';
import 'package:descpy_app/core/domain/health_repository.dart';
import 'package:descpy_app/features/apps/data/http_apps_repository.dart';
import 'package:descpy_app/features/apps/domain/apps_repository.dart';
import 'package:descpy_app/features/camera/data/http_camera_repository.dart';
import 'package:descpy_app/features/camera/domain/camera_repository.dart';
import 'package:descpy_app/features/dex/data/http_dex_repository.dart';
import 'package:descpy_app/features/dex/domain/dex_repository.dart';
import 'package:descpy_app/features/mirror/data/http_mirror_repository.dart';
import 'package:descpy_app/features/mirror/domain/mirror_repository.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

/// Overridden in `main` with the result of [AppConfig.load].
final appConfigProvider = Provider<AppConfig>(
  (ref) => AppConfig.fromEnvironment(),
);

final sidecarClientProvider = Provider<SidecarClient>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return SidecarClient(
    baseUrl: ref.watch(appConfigProvider).sidecarBaseUrl,
    client: client,
  );
});

final healthRepositoryProvider = Provider<HealthRepository>(
  (ref) => HttpHealthRepository(ref.watch(sidecarClientProvider)),
);

final devicesRepositoryProvider = Provider<DevicesRepository>(
  (ref) => HttpDevicesRepository(ref.watch(sidecarClientProvider)),
);

final mirrorRepositoryProvider = Provider<MirrorRepository>(
  (ref) => HttpMirrorRepository(ref.watch(sidecarClientProvider)),
);

final dexRepositoryProvider = Provider<DexRepository>(
  (ref) => HttpDexRepository(ref.watch(sidecarClientProvider)),
);

final cameraRepositoryProvider = Provider<CameraRepository>(
  (ref) => HttpCameraRepository(ref.watch(sidecarClientProvider)),
);

final appsRepositoryProvider = Provider<AppsRepository>(
  (ref) => HttpAppsRepository(ref.watch(sidecarClientProvider)),
);
