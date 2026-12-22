import 'dart:ffi';
import 'dart:io';

/// `fake_sidecar.dart` as a real executable, and the folder where it notes its starts.
class FakeSidecarExe {
  FakeSidecarExe._(this._root, this.path);

  final Directory _root;
  final String path;
  var _runs = 0;

  /// Compiles it with the Dart SDK that comes with Flutter. Call it once per test file.
  static Future<FakeSidecarExe> compile() async {
    final root = await Directory.systemTemp.createTemp('descpy fake sidecar ');
    final path = '${root.path}${Platform.pathSeparator}fake_sidecar.exe';
    final result = await Process.run(_dart(), [
      'compile',
      'exe',
      'test/support/fake_sidecar.dart',
      '-o',
      path,
    ]);
    if (result.exitCode != 0) {
      throw StateError('compile failed: ${result.stdout}${result.stderr}');
    }
    return FakeSidecarExe._(root, path);
  }

  /// A fresh folder for one test.
  Directory newFolder() =>
      Directory('${_root.path}${Platform.pathSeparator}run${_runs++}')
        ..createSync();

  Future<void> delete() => _root.delete(recursive: true);

  static String _dart() {
    // Tests run in `<flutter>/bin/cache/artifacts/engine/<platform>/flutter_tester`.
    var folder = File(Platform.resolvedExecutable).parent;
    while (!Directory('${folder.path}/dart-sdk').existsSync()) {
      if (folder.path == folder.parent.path) {
        throw StateError('no Dart SDK above ${Platform.resolvedExecutable}');
      }
      folder = folder.parent;
    }
    final name = Platform.isWindows ? 'dart.exe' : 'dart';
    return '${folder.path}/dart-sdk/bin/$name';
  }
}

/// The process IDs of all starts so far, oldest first.
List<int> startedPids(Directory folder) {
  final file = File('${folder.path}/starts.txt');
  if (!file.existsSync()) return const [];
  return [...file.readAsLinesSync().map(int.parse)];
}

/// Whether a process with this ID is running.
bool isProcessRunning(int pid) {
  if (!Platform.isWindows) {
    return Process.runSync('kill', ['-0', '$pid']).exitCode == 0;
  }
  // Asking `tasklist` takes a second each time.
  final handle = _openProcess(_synchronize, 0, pid);
  if (handle == 0) return false;
  final isRunning = _waitForSingleObject(handle, 0) == _waitTimeout;
  _closeHandle(handle);
  return isRunning;
}

const _synchronize = 0x00100000;
const _waitTimeout = 0x102;

final _kernel32 = DynamicLibrary.open('kernel32.dll');
final _openProcess = _kernel32
    .lookupFunction<
      IntPtr Function(Uint32, Int32, Uint32),
      int Function(int, int, int)
    >('OpenProcess');
final _waitForSingleObject = _kernel32
    .lookupFunction<Uint32 Function(IntPtr, Uint32), int Function(int, int)>(
      'WaitForSingleObject',
    );
final _closeHandle = _kernel32
    .lookupFunction<Int32 Function(IntPtr), int Function(int)>('CloseHandle');
