import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/theme/status_colors.dart';
import 'package:material_ui/material_ui.dart';

/// One device. Only a ready one can be selected.
class DeviceTile extends StatelessWidget {
  const DeviceTile({
    required this.device,
    required this.isSelected,
    required this.onSelect,
    this.action,
    super.key,
  });

  static const _dotSize = 10.0;
  static const _infoWidth = 420.0;
  static const _radius = BorderRadius.all(Radius.circular(12));

  final Device device;
  final bool isSelected;
  final VoidCallback onSelect;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      container: true,
      button: device.isReady,
      selected: isSelected,
      child: Material(
        color: isSelected ? colors.secondaryContainer : colors.surfaceContainer,
        shape: RoundedRectangleBorder(
          borderRadius: _radius,
          side: BorderSide(
            color: isSelected ? colors.primary : Colors.transparent,
          ),
        ),
        child: InkWell(
          borderRadius: _radius,
          onTap: device.isReady ? onSelect : null,
          child: Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            // Wraps so that the action moves below the name in a narrow window.
            child: Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 16,
              runSpacing: 12,
              children: [
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: _infoWidth),
                  child: _info(context),
                ),
                ?action,
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _info(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        _stateDot(context),
        const SizedBox(width: 16),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(device.name, style: theme.textTheme.titleMedium),
              Text(
                switch (device.state) {
                  DeviceState.ready => device.serial,
                  DeviceState.unauthorized =>
                    'Allow USB debugging on your phone',
                  DeviceState.offline => 'Disconnected, reconnect the cable',
                },
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
        if (isSelected) ...[
          const SizedBox(width: 12),
          Icon(Icons.check, color: theme.colorScheme.primary),
        ],
      ],
    );
  }

  /// Sighted users also get the state from the hint and the missing action.
  Widget _stateDot(BuildContext context) {
    final statusColors = StatusColors.of(context);
    final (label, color) = switch (device.state) {
      DeviceState.ready => ('Ready', statusColors.ready),
      DeviceState.unauthorized => ('Not authorized', statusColors.issue),
      DeviceState.offline => ('Offline', Theme.of(context).colorScheme.outline),
    };
    return Semantics(
      label: label,
      child: Container(
        width: _dotSize,
        height: _dotSize,
        decoration: BoxDecoration(color: color, shape: BoxShape.circle),
      ),
    );
  }
}
