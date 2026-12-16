/// The descpy-api calls the app uses. Failures throw a `SidecarException`.
abstract interface class SidecarApi {
  Future<String> fetchScrcpyVersion();

  /// Completes once scrcpy was started, not once a device is mirrored.
  Future<void> openMirror();
}
