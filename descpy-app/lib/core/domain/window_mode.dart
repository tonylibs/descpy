/// How scrcpy opens its window, shared by Mirror and Dex.
enum WindowMode {
  normal('normal', 'Normal'),
  alwaysOnTop('always_on_top', 'Always on top'),
  fullscreen('fullscreen', 'Fullscreen');

  const WindowMode(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static WindowMode parse(Object? raw) {
    for (final mode in values) {
      if (mode.apiValue == raw) return mode;
    }
    throw FormatException('unknown window mode: $raw');
  }
}
