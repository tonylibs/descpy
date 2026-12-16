import 'package:descpy_app/core/api/sidecar_api.dart';

class FakeSidecarApi implements SidecarApi {
  FakeSidecarApi({this.version = '5.0', this.versionError, this.mirrorError});

  String version;
  Exception? versionError;
  Exception? mirrorError;
  int mirrorCalls = 0;

  @override
  Future<String> fetchScrcpyVersion() async {
    if (versionError case final error?) throw error;
    return version;
  }

  @override
  Future<void> openMirror() async {
    mirrorCalls++;
    if (mirrorError case final error?) throw error;
  }
}
