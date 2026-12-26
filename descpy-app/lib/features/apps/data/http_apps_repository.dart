import 'dart:typed_data';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/features/apps/data/app_icons_json.dart';
import 'package:descpy_app/features/apps/data/apps_json.dart';
import 'package:descpy_app/features/apps/domain/apps_repository.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';

class HttpAppsRepository implements AppsRepository {
  const HttpAppsRepository(this._client);

  // The sidecar gives a device 30 seconds to list its apps. Opening an app may list
  // them first.
  static const _timeout = Duration(seconds: 35);

  final SidecarClient _client;

  @override
  Future<List<DeviceApp>> fetchDeviceApps(String serial) => _client.get(
    ['devices', serial, 'apps'],
    parse: parseApps,
    timeout: _timeout,
  );

  @override
  Future<Map<String, Uint8List>> fetchAppIcons(
    String serial,
    List<String> packages,
  ) => _client.postForAnswer(
    ['devices', serial, 'apps', 'icons'],
    body: {'packages': packages},
    headers: const {'x-descpy-app-icons': '1'},
    maxBytes: maxAppIconsAnswerBytes,
    parse: (body) => parseAppIcons(body, packages),
  );

  @override
  Future<void> runApp({
    required String serial,
    required String package,
    int? templateId,
  }) => _client.post(
    const ['apps', 'run'],
    body: {'serial': serial, 'package': package, 'template_id': ?templateId},
    timeout: _timeout,
  );
}
