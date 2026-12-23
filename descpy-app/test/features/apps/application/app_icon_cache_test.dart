import 'dart:async';

import 'package:descpy_app/features/apps/application/app_icon_cache.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_sidecar_api.dart';

void main() {
  test(
    'batches at most twelve packages, deduplicates and remembers missing icons',
    () async {
      final api = FakeSidecarApi();
      final cache = AppIconCache(api, pixel.serial);
      addTearDown(cache.dispose);
      await Future.wait([
        for (var i = 0; i < 25; i++) cache.read('app.test$i'),
        cache.read('app.test0'),
      ]);
      expect(api.appIconCalls.map((call) => call.packages.length), [12, 12, 1]);
      await cache.read('app.test24');
      expect(api.appIconCalls, hasLength(3));
    },
  );

  test(
    'dispose drops pending batches and ignores any old completion',
    () async {
      final api = FakeSidecarApi();
      final gate = api.appIconsGate = Completer<void>();
      final cache = AppIconCache(api, pixel.serial);
      final pending = [for (var i = 0; i < 13; i++) cache.read('app.test$i')];
      await Future<void>.delayed(Duration.zero);
      expect(api.appIconCalls, hasLength(1));

      cache.dispose();
      expect(await Future.wait(pending), everyElement(isNull));
      gate.complete();
      await Future<void>.delayed(Duration.zero);
      expect(api.appIconCalls, hasLength(1));
    },
  );
}
