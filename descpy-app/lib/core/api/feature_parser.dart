import 'package:descpy_app/core/api/feature.dart';

/// Reads the sidecar's answers about features. Anything unexpected throws a
/// [FormatException].
abstract final class FeatureParser {
  static List<Feature> parseFeatures(Object? body) => switch (body) {
    {'features': final List<Object?> items} => _unique([
      for (final item in items) _parseFeature(item),
    ], (feature) => feature.id),
    _ => throw const FormatException('no features'),
  };

  static DeviceChoices parseChoices(Object? body) => switch (body) {
    {'choices': final List<Object?> items, 'value': final String value} =>
      DeviceChoices(choices: _parseChoices(items, value), value: value),
    _ => throw const FormatException('no choices'),
  };

  static Feature _parseFeature(Object? item) => switch (item) {
    {
      'id': final String id,
      'name': final String name,
      'description': final String description,
      'options': final List<Object?> options,
    } =>
      Feature(
        id: id,
        name: name,
        description: description,
        options: _unique([
          for (final option in options) _parseOption(option),
        ], (option) => option.id),
      ),
    _ => throw const FormatException('not a feature'),
  };

  static FeatureOption _parseOption(Object? item) => switch (item) {
    {
      'id': final String id,
      'name': final String name,
      'choices': final List<Object?> choices,
      'value': final String value,
      'depends_on_device': final bool dependsOnDevice,
    } =>
      FeatureOption(
        id: id,
        name: name,
        choices: _parseChoices(choices, value),
        value: value,
        dependsOnDevice: dependsOnDevice,
      ),
    _ => throw const FormatException('not an option'),
  };

  /// Also checks that [value], which will be selected, is one of them.
  static List<Choice> _parseChoices(List<Object?> items, String value) {
    final choices = _unique([
      for (final item in items)
        switch (item) {
          {'value': final String value, 'name': final String name} => Choice(
            value: value,
            name: name,
          ),
          _ => throw const FormatException('not a choice'),
        },
    ], (choice) => choice.value);
    if (!choices.any((choice) => choice.value == value)) {
      throw const FormatException('the value is not a choice');
    }
    return choices;
  }

  /// Ids tell the entries apart on screen, so a repeated one can't be shown.
  static List<T> _unique<T>(List<T> items, String Function(T) idOf) {
    if (items.map(idOf).toSet().length != items.length) {
      throw const FormatException('repeated id');
    }
    return items;
  }
}
