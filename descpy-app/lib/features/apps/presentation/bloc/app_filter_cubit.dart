import 'package:descpy_app/features/apps/domain/app_filter.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

/// Which apps the user wants to see, kept while the app runs.
class AppFilterCubit extends Cubit<AppFilter> {
  AppFilterCubit() : super(AppFilter.user);

  void select(AppFilter filter) => emit(filter);
}
