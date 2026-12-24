import 'package:descpy_app/app_mode.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('starts with Mirror and changes to the selected mode', () {
    final cubit = AppModeCubit();
    addTearDown(cubit.close);
    expect(cubit.state, AppMode.mirror);
    cubit.select(AppMode.apps);
    expect(cubit.state, AppMode.apps);
  });
}
