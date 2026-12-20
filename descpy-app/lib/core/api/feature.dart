/// Something descpy can run on a device, as the sidecar defines it.
class Feature {
  const Feature({
    required this.id,
    required this.name,
    required this.description,
    required this.options,
  });

  final String id;
  final String name;
  final String description;
  final List<FeatureOption> options;
}

/// Something the user can choose for a [Feature].
class FeatureOption {
  const FeatureOption({
    required this.id,
    required this.name,
    required this.choices,
    required this.value,
    this.dependsOnDevice = false,
  });

  final String id;
  final String name;
  final List<Choice> choices;

  /// The value last used, or the default. Always one of [choices].
  final String value;

  /// Whether a device can have other choices, which have to be loaded for it.
  final bool dependsOnDevice;
}

/// One value that an option can have.
class Choice {
  const Choice({required this.value, required this.name});

  final String value;
  final String name;
}

/// What an option offers on one device.
class DeviceChoices {
  const DeviceChoices({required this.choices, required this.value});

  final List<Choice> choices;

  /// The value last used, or the default. Always one of [choices].
  final String value;
}
