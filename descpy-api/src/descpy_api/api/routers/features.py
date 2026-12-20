from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from descpy_api.api.deps import provide_list_choices, provide_list_features, provide_run_feature
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.features import (
    ChoicesResponse,
    DeviceSerial,
    FeaturesResponse,
    RunRequest,
)
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.features.list_choices import ListChoices
from descpy_api.application.features.list_features import ListFeatures
from descpy_api.application.features.run_feature import RunFeature

router = APIRouter(
    prefix="/features",
    tags=["features"],
    dependencies=[Depends(reject_web_pages)],
    responses=WEB_PAGE_RESPONSES,
)


def _errors(descriptions: dict[int, str]) -> dict[int | str, dict[str, Any]]:
    """Document the error responses of a route."""
    return {
        code: {"model": ToolErrorResponse, "description": description}
        for code, description in descriptions.items()
    }


@router.get("", responses=_errors({503: "The saved values can't be read"}))
async def get_features(
    list_features: Annotated[ListFeatures, Depends(provide_list_features)],
) -> FeaturesResponse:
    """List what descpy can run, with the options and the values last used."""
    return FeaturesResponse.of(await list_features.execute())


@router.get(
    "/{feature_id}/options/{option_id}/choices",
    responses=_errors(
        {
            404: "There is no such feature or option",
            502: "The device didn't answer, for example because it isn't attached",
            503: "scrcpy, adb or the saved values are unavailable",
        }
    ),
)
async def get_choices(
    feature_id: str,
    option_id: str,
    serial: DeviceSerial,
    list_choices: Annotated[ListChoices, Depends(provide_list_choices)],
) -> ChoicesResponse:
    """List what an option offers on a device, such as its screens."""
    return ChoicesResponse.of(await list_choices.execute(feature_id, option_id, serial))


@router.post(
    "/{feature_id}/run",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses=_errors({404: "There is no such feature", 503: "scrcpy or adb is unavailable"}),
)
async def run_feature(
    feature_id: str,
    request: RunRequest,
    run: Annotated[RunFeature, Depends(provide_run_feature)],
) -> Response:
    """Run a feature on a device; 202 means that it was started, not that it works.

    The values are saved, and listed as the values last used from then on.
    """
    await run.execute(feature_id, request.serial, request.options)
    return Response(status_code=status.HTTP_202_ACCEPTED)
