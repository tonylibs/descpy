import 'package:descpy_app/core/application/current_value.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late CurrentValue<int> current;

  setUp(() => current = CurrentValue(1));

  test('gives a late listener the current value, then every change', () async {
    current.value = 2;
    final seen = <int>[];
    current.stream.listen(seen.add);
    await pumpEventQueue();
    current
      ..value = 3
      ..value = 4;
    await pumpEventQueue();

    expect(seen, [2, 3, 4]);
  });

  test('loses no change made while someone subscribes', () async {
    final seen = <int>[];
    current.stream.listen(seen.add);
    current.value = 2;
    await pumpEventQueue();

    expect(seen, [1, 2]);
  });

  test('works for several listeners, of which one can leave', () async {
    final first = <int>[];
    final second = <int>[];
    final subscription = current.stream.listen(first.add);
    current.stream.listen(second.add);
    await pumpEventQueue();
    await subscription.cancel();
    current.value = 2;
    await pumpEventQueue();

    expect(first, [1]);
    expect(second, [1, 2]);
  });

  test('says nothing when the value is set to an equal one', () async {
    final seen = <int>[];
    current.stream.listen(seen.add);
    await pumpEventQueue();
    current.value = 1;
    await pumpEventQueue();

    expect(seen, [1]);
  });

  test('ends its streams when closed, also later ones', () async {
    final before = current.stream.toList();
    await pumpEventQueue();
    current
      ..close()
      ..value = 2;

    expect(await before, [1]);
    expect(await current.stream.toList(), [1]);
  });
}
