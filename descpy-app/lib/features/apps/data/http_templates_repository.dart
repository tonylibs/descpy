import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/apps/data/templates_json.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:descpy_app/features/apps/domain/templates_repository.dart';

class HttpTemplatesRepository implements TemplatesRepository {
  const HttpTemplatesRepository(this._client);

  static const _notFound = 404;
  static const _conflict = 409;

  final SidecarClient _client;

  @override
  Future<TemplateList> fetchTemplates() =>
      _client.get(const ['templates'], parse: parseTemplates);

  @override
  Future<TemplateSaveResult> saveTemplate(
    TemplateDraft draft, {
    int? id,
  }) async {
    final body = templateJson(draft);
    try {
      final saved = id == null
          ? await _client.postForAnswer(
              const ['templates'],
              body: body,
              parse: parseTemplate,
            )
          : await _client.putForAnswer(
              ['templates', '$id'],
              body: body,
              parse: parseTemplate,
            );
      return TemplateSaved(saved);
    } on SidecarResponseException catch (error) {
      if (error.statusCode == _conflict) return const TemplateNameTaken();
      rethrow;
    }
  }

  @override
  Future<void> deleteTemplate(int id) async {
    try {
      await _client.delete(['templates', '$id']);
    } on SidecarResponseException catch (error) {
      if (error.statusCode != _notFound) rethrow;
    }
  }

  @override
  Future<void> selectTemplate(int id) =>
      _client.put(const ['templates', 'selected'], body: {'id': id});
}
