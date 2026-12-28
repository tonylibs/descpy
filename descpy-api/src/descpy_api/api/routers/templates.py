from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Response, status

from descpy_api.api.deps import (
    provide_create_template,
    provide_delete_template,
    provide_list_templates,
    provide_select_template,
    provide_update_template,
)
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.templates import (
    MAX_TEMPLATE_ID,
    TemplateCreateRequest,
    TemplateResponse,
    TemplateSelectionRequest,
    TemplatesResponse,
    TemplateUpdateRequest,
)
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.templates.create_template import CreateTemplate
from descpy_api.application.templates.delete_template import DeleteTemplate
from descpy_api.application.templates.list_templates import ListTemplates
from descpy_api.application.templates.select_template import SelectTemplate
from descpy_api.application.templates.update_template import UpdateTemplate

router = APIRouter(
    prefix="/templates",
    tags=["templates"],
    dependencies=[Depends(reject_web_pages)],
    responses={
        **WEB_PAGE_RESPONSES,
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "The database can't be used",
        },
    },
)

_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {
        "model": ToolErrorResponse,
        "description": "There is no such template",
    }
}
_NAME_TAKEN: dict[int | str, dict[str, Any]] = {
    status.HTTP_409_CONFLICT: {
        "model": ToolErrorResponse,
        "description": "Another template has this name",
    }
}

# Starts at 1, so Default can't be changed or deleted.
UserTemplateId = Annotated[int, Path(ge=1, le=MAX_TEMPLATE_ID)]


@router.get("")
async def get_templates(
    list_templates: Annotated[ListTemplates, Depends(provide_list_templates)],
) -> TemplatesResponse:
    """List all templates, the built-in Default first, and tell which one is picked."""
    return TemplatesResponse.of(await list_templates.execute())


@router.post("", status_code=status.HTTP_201_CREATED, responses=_NAME_TAKEN)
async def create_template(
    request: TemplateCreateRequest,
    create: Annotated[CreateTemplate, Depends(provide_create_template)],
) -> TemplateResponse:
    """Store a new template. This doesn't pick it."""
    return TemplateResponse.of(await create.execute(request.name, request.to_settings()))


# Before the routes with an id, or "selected" would be taken for one.
@router.put(
    "/selected",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=_NOT_FOUND,
)
async def select_template(
    request: TemplateSelectionRequest,
    select: Annotated[SelectTemplate, Depends(provide_select_template)],
) -> Response:
    """Remember which template is picked in the app.

    `POST /apps/run` doesn't use it: name the template there.
    """
    await select.execute(request.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{template_id}", responses={**_NOT_FOUND, **_NAME_TAKEN})
async def update_template(
    template_id: UserTemplateId,
    request: TemplateUpdateRequest,
    update: Annotated[UpdateTemplate, Depends(provide_update_template)],
) -> TemplateResponse:
    """Replace the name and every setting of a template. Open windows stay as they are."""
    template = await update.execute(template_id, request.name, request.to_settings())
    return TemplateResponse.of(template)


@router.delete(
    "/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=_NOT_FOUND,
)
async def delete_template(
    template_id: UserTemplateId,
    delete: Annotated[DeleteTemplate, Depends(provide_delete_template)],
) -> Response:
    """Delete a template. If it was the picked one, Default is picked from then on."""
    await delete.execute(template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
