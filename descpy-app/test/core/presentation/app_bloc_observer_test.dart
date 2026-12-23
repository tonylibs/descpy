import 'package:descpy_app/core/presentation/app_bloc_observer.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

class _Failing extends Cubit<int> {
  _Failing() : super(0);

  void fail(StackTrace trace) => addError(const FormatException('odd'), trace);
}

void main() {
  test('logs an error with its stack trace', () {
    final previousObserver = Bloc.observer;
    final previousPrint = debugPrint;
    addTearDown(() {
      Bloc.observer = previousObserver;
      debugPrint = previousPrint;
    });
    final logged = <String?>[];
    debugPrint = (message, {wrapWidth}) => logged.add(message);
    Bloc.observer = const AppBlocObserver();

    _Failing().fail(StackTrace.fromString('#0 somewhere'));

    expect(logged.single, contains('_Failing'));
    expect(logged.single, contains('FormatException: odd'));
    expect(logged.single, contains('#0 somewhere'));
  });
}
