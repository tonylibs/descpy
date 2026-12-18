import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/features/devices/device_tile.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// The attached devices, with [actionBuilder]'s widget on each ready one.
class DevicesSection extends ConsumerWidget {
  const DevicesSection({required this.actionBuilder, super.key});

  static const _maxWidth = 720.0;

  final Widget Function(Device device) actionBuilder;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Watched only while ready, as `devicesProvider` asks for.
    final devices = ref.watch(canMirrorProvider)
        ? ref.watch(devicesProvider)
        : null;
    final canRefresh = devices != null && !devices.isLoading;

    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: _maxWidth),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Semantics(
                  header: true,
                  child: Text(
                    'Devices',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Refresh devices',
                onPressed: canRefresh
                    ? () => ref.invalidate(devicesProvider)
                    : null,
                icon: const Icon(Icons.refresh),
              ),
            ],
          ),
          // A failed load keeps the previous value, which may be reconnecting.
          if (devices case AsyncValue(
            hasError: false,
            value: DeviceList(isReconnecting: true),
          ))
            const _ReconnectingHint(),
          const SizedBox(height: 8),
          devices == null ? _notReady(ref) : _body(ref, devices),
        ],
      ),
    );
  }

  Widget _notReady(WidgetRef ref) {
    final health = ref.watch(healthProvider);
    final isFirstCheck = !health.hasValue && !health.hasError;
    return isFirstCheck
        ? const _Message('Looking for devices…')
        : const _Message('Devices appear here once descpy is ready.');
  }

  Widget _body(WidgetRef ref, AsyncValue<DeviceList> devices) {
    return switch (devices) {
      // Comes first: a failed load still carries the previous list.
      AsyncValue(hasError: true) => const _Message(
        "Couldn't load devices. Refresh to try again.",
      ),
      AsyncValue(value: DeviceList(:final devices)) when devices.isEmpty =>
        const _Message('Plug in an Android phone with USB debugging on'),
      AsyncValue(value: DeviceList(:final devices)) => _list(ref, devices),
      _ => const _Message('Looking for devices…'),
    };
  }

  Widget _list(WidgetRef ref, List<Device> devices) {
    final selected = ref.watch(selectedDeviceProvider);
    return Column(
      spacing: 8,
      children: [
        for (final device in devices)
          DeviceTile(
            // Keeps a row's state, such as a launch result, when others change.
            key: ValueKey(device.serial),
            device: device,
            isSelected: device.serial == selected?.serial,
            onSelect: () =>
                ref.read(selectedSerialProvider.notifier).select(device),
            action: device.isReady ? actionBuilder(device) : null,
          ),
      ],
    );
  }
}

/// Shown while the list may be outdated because updates stopped.
class _ReconnectingHint extends StatelessWidget {
  const _ReconnectingHint();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Semantics(
      liveRegion: true,
      child: Text(
        'Reconnecting…',
        style: theme.textTheme.bodySmall?.copyWith(
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
    );
  }
}

/// A text in place of the list, announced to screen readers when it changes.
class _Message extends StatelessWidget {
  const _Message(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 32),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: colors.outlineVariant),
      ),
      child: Semantics(
        liveRegion: true,
        child: Text(
          text,
          textAlign: TextAlign.center,
          style: TextStyle(color: colors.onSurfaceVariant),
        ),
      ),
    );
  }
}
