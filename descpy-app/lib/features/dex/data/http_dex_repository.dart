import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/features/dex/data/dex_json.dart';
import 'package:descpy_app/features/dex/domain/dex_repository.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';

class HttpDexRepository implements DexRepository {
  const HttpDexRepository(this._client);

  final SidecarClient _client;

  @override
  Future<DexSettings> fetchDexSettings() =>
      _client.get(const ['dex', 'settings'], parse: parseDexSettings);

  @override
  Future<void> runDex({
    required String serial,
    required DexSettings settings,
  }) => _client.post(const ['dex', 'run'], body: dexRunJson(serial, settings));
}
