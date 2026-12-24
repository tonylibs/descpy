import 'package:descpy_app/features/apps/domain/app_filter.dart';
import 'package:descpy_app/features/apps/presentation/bloc/app_filter_cubit.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('starts with the user apps and changes to the selected filter', () {
    final cubit = AppFilterCubit();
    addTearDown(cubit.close);
    expect(cubit.state, AppFilter.user);
    cubit.select(AppFilter.all);
    expect(cubit.state, AppFilter.all);
  });
}
