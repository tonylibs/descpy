import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/apps/data/http_templates_repository.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/templates_repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const defaultJson = <String, Object?>{
  'id': 0,
  'name': 'Default',
  'built_in': true,
  'starting_size': 'phone',
  'on_close': 'close',
  'on_open': 'resume',
  'keyboard': 'phone',
  'audio': true,
  'quality': 'best',
};
const videoJson = <String, Object?>{
  'id': 3,
  'name': 'Điện thoại 📞',
  'built_in': false,
  'starting_size': '1440p',
  'on_close': 'move',
  'on_open': 'restart',
  'keyboard': 'window',
  'audio': false,
  'quality': 'low',
};
const videoSettings = TemplateSettings(
  startingSize: StartingSize.quadHd,
  onClose: OnClose.move,
  onOpen: OnOpen.restart,
  keyboard: TemplateKeyboard.window,
  audio: false,
  quality: TemplateQuality.low,
);
const video = AppTemplate(
  id: 3,
  name: 'Điện thoại 📞',
  settings: videoSettings,
);

void main() {
  late List<http.Request> sent;
  setUp(() => sent = []);

  HttpTemplatesRepository apiThat(http.Response Function() answer) =>
      HttpTemplatesRepository(
        SidecarClient(
          baseUrl: Uri.parse('http://127.0.0.1:8000'),
          client: MockClient((request) async {
            sent.add(request);
            return answer();
          }),
        ),
      );
  HttpTemplatesRepository apiAnswering(Object? body, [int status = 200]) =>
      apiThat(
        // As FastAPI answers: UTF-8 without naming it.
        () => http.Response.bytes(
          utf8.encode(jsonEncode(body)),
          status,
          headers: {'content-type': 'application/json'},
        ),
      );
  Object? sentBody() => jsonDecode(sent.single.body);

  group('fetchTemplates', () {
    test('parses every template and the picked one', () async {
      final list = await apiAnswering({
        'templates': [defaultJson, videoJson],
        'selected_id': 3,
      }).fetchTemplates();

      expect(sent.single.method, 'GET');
      expect(sent.single.url.path, '/templates');
      expect(list.templates, const [AppTemplate.builtIn, video]);
      expect(list.selected, video);
    });

    for (final (name, size) in [
      ('phone', StartingSize.phone),
      ('tablet', StartingSize.tablet),
      ('1080p', StartingSize.fullHd),
      ('1440p', StartingSize.quadHd),
    ]) {
      test('knows the size $name', () async {
        final list = await apiAnswering({
          'templates': [
            defaultJson,
            {...videoJson, 'starting_size': name},
          ],
          'selected_id': 0,
        }).fetchTemplates();
        expect(list.templates.last.settings.startingSize, size);
      });
    }

    for (final (reason, body) in <(String, Object?)>[
      ('no list', const {'selected_id': 0}),
      (
        'no picked template',
        const {
          'templates': [defaultJson],
        },
      ),
      (
        'an entry that is no object',
        const {
          'templates': [1],
          'selected_id': 0,
        },
      ),
      (
        'no Default',
        const {
          'templates': [videoJson],
          'selected_id': 3,
        },
      ),
      (
        'the same id twice',
        const {
          'templates': [defaultJson, videoJson, videoJson],
          'selected_id': 0,
        },
      ),
      (
        'a picked template that is not listed',
        const {
          'templates': [defaultJson],
          'selected_id': 3,
        },
      ),
      for (final field in videoJson.keys)
        (
          'a wrong $field',
          {
            'templates': [
              defaultJson,
              {
                ...videoJson,
                field: const ['odd'],
              },
            ],
            'selected_id': 0,
          },
        ),
      (
        'an unknown choice',
        {
          'templates': [
            defaultJson,
            {...videoJson, 'quality': 'ultra'},
          ],
          'selected_id': 0,
        },
      ),
    ]) {
      test('rejects an answer with $reason', () {
        expect(
          apiAnswering(body).fetchTemplates(),
          throwsA(SidecarClient.unexpectedResponse),
        );
      });
    }
  });

  group('saveTemplate', () {
    const draft = TemplateDraft(
      name: ' Điện thoại 📞 ',
      settings: videoSettings,
    );
    final body = {...videoJson, 'name': draft.name}
      ..remove('id')
      ..remove('built_in');

    test('creates a new template', () async {
      final result = await apiAnswering(videoJson, 201).saveTemplate(draft);

      expect(sent.single.method, 'POST');
      expect(sent.single.url.path, '/templates');
      expect(
        sent.single.headers['content-type'],
        startsWith('application/json'),
      );
      expect(sentBody(), body);
      expect(result, const TemplateSaved(video));
    });

    test('replaces a saved one', () async {
      final result = await apiAnswering(videoJson).saveTemplate(draft, id: 3);

      expect(sent.single.method, 'PUT');
      expect(sent.single.url.path, '/templates/3');
      expect(sentBody(), body);
      expect(result, const TemplateSaved(video));
    });

    test('says that the name is taken', () async {
      final api = apiAnswering({'detail': 'taken'}, 409);
      expect(await api.saveTemplate(draft), const TemplateNameTaken());
      expect(await api.saveTemplate(draft, id: 3), const TemplateNameTaken());
    });

    for (final status in [404, 422, 503]) {
      test('fails with $status', () {
        expect(
          apiAnswering({'detail': 'no'}, status).saveTemplate(draft, id: 3),
          throwsA(SidecarResponseException('no', statusCode: status)),
        );
      });
    }

    test('rejects a malformed answer', () {
      expect(
        apiAnswering(const <String, Object?>{}).saveTemplate(draft),
        throwsA(SidecarClient.unexpectedResponse),
      );
    });
  });

  group('deleteTemplate', () {
    test('deletes one', () async {
      await apiThat(() => http.Response('', 204)).deleteTemplate(3);
      expect(sent.single.method, 'DELETE');
      expect(sent.single.url.path, '/templates/3');
    });

    test('is done when it is gone already', () async {
      await apiAnswering({'detail': 'gone'}, 404).deleteTemplate(3);
      expect(sent, hasLength(1));
    });

    test('fails otherwise', () {
      expect(
        apiAnswering({'detail': 'no'}, 503).deleteTemplate(3),
        throwsA(const SidecarResponseException('no', statusCode: 503)),
      );
    });
  });

  group('selectTemplate', () {
    test('sends the id', () async {
      await apiThat(() => http.Response('', 204)).selectTemplate(3);
      expect(sent.single.method, 'PUT');
      expect(sent.single.url.path, '/templates/selected');
      expect(sentBody(), {'id': 3});
    });

    test('fails for an unknown one', () {
      expect(
        apiAnswering({'detail': 'gone'}, 404).selectTemplate(3),
        throwsA(const SidecarResponseException('gone', statusCode: 404)),
      );
    });
  });
}
