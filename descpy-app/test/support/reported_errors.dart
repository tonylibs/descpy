import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

/// The errors that blocs report with `addError` until the test ends.
///
/// Call it before creating a bloc, which looks up the observer only then.
List<Object> reportedErrors() {
  final errors = <Object>[];
  final previous = Bloc.observer;
  Bloc.observer = _Recorder(errors);
  addTearDown(() => Bloc.observer = previous);
  return errors;
}

class _Recorder extends BlocObserver {
  const _Recorder(this._errors);

  final List<Object> _errors;

  @override
  void onError(BlocBase<Object?> bloc, Object error, StackTrace stackTrace) {
    _errors.add(error);
    super.onError(bloc, error, stackTrace);
  }
}
