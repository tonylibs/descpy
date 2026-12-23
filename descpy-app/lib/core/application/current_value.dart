import 'dart:async';

/// A value that others can follow. Each listener gets the current value first and
/// then every change, so it can't miss one in between.
class CurrentValue<T> {
  CurrentValue(this._value);

  T _value;
  final _listeners = <MultiStreamController<T>>{};
  var _isClosed = false;

  late final Stream<T> stream = Stream.multi((listener) {
    listener.add(_value);
    if (_isClosed) {
      unawaited(listener.close());
      return;
    }
    _listeners.add(listener);
    listener.onCancel = () => _listeners.remove(listener);
  });

  T get value => _value;

  /// Ignored when equal to the current value, and after [close].
  set value(T next) {
    if (_isClosed || next == _value) return;
    _value = next;
    for (final listener in _listeners) {
      listener.add(next);
    }
  }

  /// Ends every stream. The last value can still be read.
  void close() {
    _isClosed = true;
    for (final listener in _listeners) {
      unawaited(listener.close());
    }
    _listeners.clear();
  }
}
