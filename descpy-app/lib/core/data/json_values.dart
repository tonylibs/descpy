/// The value of [values] that the API calls [raw].
T parseApiValue<T extends Enum>(
  Object? raw,
  List<T> values,
  Object Function(T value) apiValueOf,
) {
  for (final value in values) {
    if (apiValueOf(value) == raw) return value;
  }
  throw FormatException('unknown $T: $raw');
}
