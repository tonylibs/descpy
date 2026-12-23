import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/message_box.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/devices/presentation/device_tile.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The attached devices, of which the user selects the one to use.
class DevicesSection extends ConsumerWidget {
  const DevicesSection({super.key});

  static const _maxWidth = 720.0;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Watched only while healthy, as `devicesProvider` asks for.
    final devices = ref.watch(isHealthyProvider)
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
                  child: StyledText(
                    'Devices',
                    style: TextStyler().style($headingText.mix()),
                  ),
                ),
              ),
              AppIconButton(
                icon: Icons.refresh,
                tooltip: 'Refresh devices',
                onPressed: canRefresh
                    ? () => ref.invalidate(devicesProvider)
                    : null,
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
        ? const MessageBox('Looking for devices…')
        : const MessageBox('Devices appear here once descpy is ready.');
  }

  Widget _body(WidgetRef ref, AsyncValue<DeviceList> devices) {
    return switch (devices) {
      // Comes first: a failed load still carries the previous list.
      AsyncValue(hasError: true) => const MessageBox(
        "Couldn't load devices. Refresh to try again.",
      ),
      AsyncValue(value: DeviceList(:final devices)) when devices.isEmpty =>
        const MessageBox('Plug in an Android phone with USB debugging on'),
      AsyncValue(value: DeviceList(:final devices)) => _list(ref, devices),
      _ => const MessageBox('Looking for devices…'),
    };
  }

  Widget _list(WidgetRef ref, List<Device> devices) {
    final selected = ref.watch(selectedDeviceProvider);
    return Column(
      spacing: 8,
      children: [
        for (final device in devices)
          DeviceTile(
            // Keeps a row's state, such as keyboard focus, when others change.
            key: ValueKey(device.serial),
            device: device,
            isSelected: device.serial == selected?.serial,
            onSelect: () =>
                ref.read(selectedSerialProvider.notifier).select(device),
          ),
      ],
    );
  }
}

/// Shown while the list may be outdated because updates stopped.
class _ReconnectingHint extends StatelessWidget {
  const _ReconnectingHint();

  static final _style = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: StyledText('Reconnecting…', style: _style),
    );
  }
}
