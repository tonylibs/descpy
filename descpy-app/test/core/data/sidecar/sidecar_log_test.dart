import 'dart:io';

import 'package:descpy_app/core/data/sidecar/sidecar_log.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late Directory root;
  late String folder;

  setUp(() {
    root = Directory.systemTemp.createTempSync('descpy log ');
    folder = '${root.path}${Platform.pathSeparator}logs';
  });
  tearDown(() => root.deleteSync(recursive: true));

  void logOnce(String text) => SidecarLog.open(folder)
    ..add(text.codeUnits)
    ..close();

  String read(String name) => File('$folder/$name').readAsStringSync();

  test('keeps the log of the run before, and no older one', () {
    logOnce('first');
    logOnce('second');
    logOnce('third');

    expect(read('sidecar.log'), 'third');
    expect(read('sidecar.previous.log'), 'second');
    expect(Directory(folder).listSync(), hasLength(2));
  });

  test('puts the time in front of a note', () {
    SidecarLog.open(folder)
      ..note('something happened')
      ..close();

    expect(
      read('sidecar.log'),
      matches(
        RegExp(r'^\d{4}-\d\d-\d\dT[\d:.]+ descpy: something happened\n$'),
      ),
    );
  });

  test('drops everything without a usable folder', () {
    final file = File('${root.path}/file')..createSync();

    for (final unusable in [null, file.path]) {
      SidecarLog.open(unusable)
        ..add([1])
        ..note('ignored')
        ..close();
    }

    expect(file.lengthSync(), 0);
  });

  test('ignores what arrives after closing', () {
    final log = SidecarLog.open(folder)..close();

    log.add([1]);

    expect(read('sidecar.log'), isEmpty);
  });
}
