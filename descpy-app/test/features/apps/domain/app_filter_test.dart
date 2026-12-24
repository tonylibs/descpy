import 'package:descpy_app/features/apps/domain/app_filter.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('matchingApps', () {
    const chrome = DeviceApp(
      name: 'Chrome',
      package: 'com.android.chrome',
      kind: AppKind.system,
    );
    const gmail = DeviceApp(
      name: 'Gmail',
      package: 'com.google.android.gm',
      kind: AppKind.system,
    );
    const zalo = DeviceApp(
      name: 'Zalo',
      package: 'com.zing.zalo',
      kind: AppKind.user,
    );
    const apps = [chrome, gmail, zalo];

    for (final (filter, search, expected) in [
      (AppFilter.user, '', [zalo]),
      (AppFilter.system, '', [chrome, gmail]),
      (AppFilter.all, '', apps),
      (AppFilter.all, 'android.CHR', [chrome]),
      (AppFilter.all, '  gMa ', [gmail]),
      (AppFilter.all, '   ', apps),
      (AppFilter.all, 'com.', apps),
      (AppFilter.user, 'chrome', <DeviceApp>[]),
    ]) {
      test('finds ${expected.length} for "$search" in ${filter.name}', () {
        expect(matchingApps(apps, filter: filter, search: search), expected);
      });
    }
  });
}
