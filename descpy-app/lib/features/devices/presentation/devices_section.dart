import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/message_box.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/devices/presentation/device_tile.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The attached devices, of which the user selects the one to use.
class DevicesSection extends StatelessWidget {
  const DevicesSection({super.key});

  static const _maxWidth = 720.0;

  @override
  Widget build(BuildContext context) {
    final isHealthy = context.select((HealthBloc bloc) => bloc.state.isHealthy);
    final devices = context.watch<DevicesBloc>().state;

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
                onPressed: isHealthy && !devices.isLoading
                    ? () => context.read<DevicesBloc>().add(
                        const DevicesRefreshRequested(),
                      )
                    : null,
              ),
            ],
          ),
          if (isHealthy && devices.isReconnecting && devices.error == null)
            const _ReconnectingHint(),
          const SizedBox(height: 8),
          isHealthy ? _body(context, devices) : const _NotReady(),
        ],
      ),
    );
  }

  Widget _body(BuildContext context, DevicesState state) {
    return switch (state) {
      DevicesState(error: _?) => const MessageBox(
        "Couldn't load devices. Refresh to try again.",
      ),
      DevicesState(devices: null) => const MessageBox('Looking for devices…'),
      DevicesState(devices: []) => const MessageBox(
        'Plug in an Android phone with USB debugging on',
      ),
      DevicesState(:final devices?, :final selected) => _list(
        context,
        devices,
        selected,
      ),
    };
  }

  Widget _list(BuildContext context, List<Device> devices, Device? selected) {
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
                context.read<DevicesBloc>().add(DeviceSelected(device)),
          ),
      ],
    );
  }
}

class _NotReady extends StatelessWidget {
  const _NotReady();

  @override
  Widget build(BuildContext context) {
    final isFirstCheck = context.select(
      (HealthBloc bloc) => bloc.state.isFirstCheck,
    );
    return MessageBox(
      isFirstCheck
          ? 'Looking for devices…'
          : 'Devices appear here once descpy is ready.',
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
