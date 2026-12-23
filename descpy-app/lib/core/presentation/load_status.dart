/// How getting something from the sidecar goes.
enum LoadStatus {
  /// Nothing is wanted now, or nothing was requested yet.
  none,
  loading,
  loaded,
  failed,
}
