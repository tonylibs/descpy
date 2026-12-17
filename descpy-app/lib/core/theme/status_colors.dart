import 'package:material_ui/material_ui.dart';

/// Success and warning colors, which Material's `ColorScheme` does not have.
class StatusColors {
  const StatusColors._({
    required this.ready,
    required this.issue,
    required this.issueContainer,
    required this.onIssueContainer,
  });

  factory StatusColors.of(BuildContext context) =>
      switch (Theme.of(context).brightness) {
        Brightness.light => _light,
        Brightness.dark => _dark,
      };

  static const _light = StatusColors._(
    ready: Color(0xFF1B7F3B),
    issue: Color(0xFFB45309),
    issueContainer: Color(0xFFFFF1D0),
    onIssueContainer: Color(0xFF4A2B00),
  );

  static const _dark = StatusColors._(
    ready: Color(0xFF6FD58B),
    issue: Color(0xFFF5B544),
    issueContainer: Color(0xFF3A2A0A),
    onIssueContainer: Color(0xFFFFE3B0),
  );

  final Color ready;
  final Color issue;
  final Color issueContainer;
  final Color onIssueContainer;
}
