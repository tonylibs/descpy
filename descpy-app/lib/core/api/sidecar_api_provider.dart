import 'package:descpy_app/core/api/http_sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/config/app_config.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

final sidecarApiProvider = Provider<SidecarApi>((ref) {
  final client = http.Client();
  ref.onDispose(client.close);
  return HttpSidecarApi(
    baseUrl: ref.watch(appConfigProvider).sidecarBaseUrl,
    client: client,
  );
});
