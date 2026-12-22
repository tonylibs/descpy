/// A stand-in for descpy-api.exe, compiled and started by `fake_sidecar_exe.dart`.
///
/// It appends its process ID to `starts.txt` in `--folder`, then listens on `--host` and
/// `--port` and answers every request like a healthy sidecar. Options change that:
///
/// - `--answer-after=<ms>`: refuse connections until then.
/// - `--never-answer`: accept requests without answering them.
/// - `--unhealthy`: report a problem.
/// - `--good-starts=<n>`: after that many starts, print an error and exit with code 3.
/// - `--print=<bytes>`: write that much output before listening.
library;

import 'dart:convert';
import 'dart:io';

Future<void> main(List<String> arguments) async {
  String? option(String name) {
    final index = arguments.indexOf('--$name');
    if (index >= 0) return arguments[index + 1];
    for (final argument in arguments) {
      if (argument.startsWith('--$name=')) {
        return argument.substring(name.length + 3);
      }
    }
    return null;
  }

  final starts = File('${option('folder')}/starts.txt')
    ..writeAsStringSync('$pid\n', mode: FileMode.append, flush: true);
  if (option('good-starts') case final limit?) {
    if (starts.readAsLinesSync().length > int.parse(limit)) {
      stderr.writeln('fake failure');
      await stderr.flush();
      exit(3);
    }
  }
  if (option('print') case final size?) {
    stdout.write('x' * int.parse(size));
    await stdout.flush();
  }
  if (option('answer-after') case final delay?) {
    await Future<void>.delayed(Duration(milliseconds: int.parse(delay)));
  }

  final server = await HttpServer.bind(
    option('host'),
    int.parse(option('port')!),
  );
  stdout.writeln('fake sidecar is listening');
  await for (final request in server) {
    if (arguments.contains('--never-answer')) continue;
    request.response
      ..headers.contentType = ContentType.json
      ..write(
        jsonEncode(
          arguments.contains('--unhealthy')
              ? {'healthy': false, 'reason': 'r', 'hint': 'h'}
              : {'healthy': true, 'reason': null, 'hint': null},
        ),
      );
    await request.response.close();
  }
}
