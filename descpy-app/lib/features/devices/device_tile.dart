import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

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
    final border = $accent.resolve(context);
    return Semantics(
      container: true,
      button: device.isReady,
      selected: isSelected,
      child: Material(
        color: (isSelected ? $selectedCard : $card).resolve(context),
        shape: RoundedRectangleBorder(
          borderRadius: _radius,
          side: BorderSide(
            // Always there, so that selecting doesn't change the size.
            color: isSelected ? border : border.withValues(alpha: 0),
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
                  child: _info(),
                ),
                ?action,
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _info() {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        _stateDot(),
        const SizedBox(width: 16),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              StyledText(
                device.name,
                style: TextStyler().style($titleText.mix()),
              ),
              StyledText(
                switch (device.state) {
                  DeviceState.ready => device.serial,
                  DeviceState.unauthorized =>
                    'Allow USB debugging on your phone',
                  DeviceState.offline => 'Disconnected, reconnect the cable',
                },
                style: TextStyler().style($smallText.mix()).color($textMuted()),
              ),
            ],
          ),
        ),
        if (isSelected) ...[
          const SizedBox(width: 12),
          StyledIcon(icon: Icons.check, style: IconStyler().color($accent())),
        ],
      ],
    );
  }

  /// Sighted users also get the state from the hint and the missing action.
  Widget _stateDot() {
    final (label, color) = switch (device.state) {
      DeviceState.ready => ('Ready', $ready),
      DeviceState.unauthorized => ('Not authorized', $issue),
      DeviceState.offline => ('Offline', $outline),
    };
    return Semantics(
      label: label,
      child: Box(
        style: BoxStyler()
            .size(_dotSize, _dotSize)
            .decoration(BoxDecorationMix(color: color(), shape: .circle)),
      ),
    );
  }
}
