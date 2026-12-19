import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// What descpy can run. Invalidate it to load it again.
///
/// Watch this and the providers below only while `canMirrorProvider` is true.
final featuresProvider = FutureProvider.autoDispose<List<Feature>>(
  (ref) => _load(ref, (api) => api.fetchFeatures()),
);

typedef ChoicesRequest = ({String featureId, String optionId, String serial});

/// What an option offers on one device. Invalidate it to ask the device again.
final choicesProvider = FutureProvider.autoDispose
    .family<DeviceChoices, ChoicesRequest>(
      (ref, request) => _load(
        ref,
        (api) => api.fetchChoices(
          featureId: request.featureId,
          optionId: request.optionId,
          serial: request.serial,
        ),
      ),
    );

/// Checks health after a failure: the service may have stopped.
Future<T> _load<T>(Ref ref, Future<T> Function(SidecarApi api) load) async {
  try {
    return await load(ref.watch(sidecarApiProvider));
  } on SidecarException {
    if (ref.mounted) ref.invalidate(healthProvider);
    rethrow;
  }
}

/// The id of the feature the user chose; null until then. Kept while the app
/// runs.
final chosenFeatureIdProvider = NotifierProvider<ChosenFeatureId, String?>(
  ChosenFeatureId.new,
);

class ChosenFeatureId extends Notifier<String?> {
  @override
  String? build() => null;

  void choose(Feature feature) => state = feature.id;
}

/// The feature that will run: the chosen one, or the first. Null until the
/// features are loaded.
final chosenFeatureProvider = Provider.autoDispose<Feature?>((ref) {
  final chosenId = ref.watch(chosenFeatureIdProvider);
  final features = switch (ref.watch(featuresProvider)) {
    // Comes first: a failed load still carries the previous features.
    AsyncValue(hasError: true) => const <Feature>[],
    AsyncValue(:final value) => value ?? const <Feature>[],
  };
  return features.where((feature) => feature.id == chosenId).firstOrNull ??
      features.firstOrNull;
});

typedef OptionKey = ({String featureId, String optionId});

/// The values the user picked. Kept while the app runs, also when the device
/// in use doesn't have them.
final pickedValuesProvider =
    NotifierProvider<PickedValues, Map<OptionKey, String>>(PickedValues.new);

class PickedValues extends Notifier<Map<OptionKey, String>> {
  @override
  Map<OptionKey, String> build() => const {};

  void pick(OptionKey option, String value) =>
      state = {...state, option: value};
}

/// An option as it is shown and will be used.
@immutable
class ShownOption {
  const ShownOption({
    required this.id,
    required this.name,
    required this.choices,
    required this.value,
    this.deviceChoices,
    this.request,
  });

  final String id;
  final String name;
  final List<Choice> choices;

  /// Always one of [choices].
  final String value;

  /// How loading the choices of the device went, if the option depends on it.
  final AsyncValue<DeviceChoices>? deviceChoices;

  /// What to ask for to load [deviceChoices] again.
  final ChoicesRequest? request;
}

/// The options of the chosen feature on the target device.
final shownOptionsProvider = Provider.autoDispose<List<ShownOption>>((ref) {
  final feature = ref.watch(chosenFeatureProvider);
  if (feature == null) return const [];
  final picked = ref.watch(pickedValuesProvider);
  final serial = ref.watch(
    targetDeviceProvider.select((device) => device?.serial),
  );
  return [
    for (final option in feature.options)
      _show(
        ref,
        option,
        request: option.dependsOnDevice && serial != null
            ? (featureId: feature.id, optionId: option.id, serial: serial)
            : null,
        picked: picked[(featureId: feature.id, optionId: option.id)],
      ),
  ];
});

ShownOption _show(
  Ref ref,
  FeatureOption option, {
  required ChoicesRequest? request,
  required String? picked,
}) {
  final loaded = request == null ? null : ref.watch(choicesProvider(request));
  final (choices, lastUsed) = switch (loaded) {
    // Also while loading again, which keeps the previous choices.
    AsyncValue(hasError: false, :final value?) => (value.choices, value.value),
    _ => (option.choices, option.value),
  };
  final isOffered = choices.any((choice) => choice.value == picked);
  return ShownOption(
    id: option.id,
    name: option.name,
    choices: choices,
    value: picked != null && isOffered ? picked : lastUsed,
    deviceChoices: loaded,
    request: request,
  );
}
