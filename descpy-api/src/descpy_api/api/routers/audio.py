from collections.abc import AsyncIterable, AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.sse import EventSourceResponse

from descpy_api.api.deps import (
    provide_follow_audio,
    provide_press_media_button,
    provide_start_audio,
    provide_stop_audio,
)
from descpy_api.api.errors import ToolErrorResponse
from descpy_api.api.schemas.audio import AudioRequest, AudioResponse, MediaButtonRequest
from descpy_api.api.schemas.devices import DeviceSerial
from descpy_api.api.shutdown import end_on_shutdown
from descpy_api.api.web_pages import WEB_PAGE_RESPONSES, reject_web_pages
from descpy_api.application.audio.follow_audio import FollowAudio
from descpy_api.application.audio.press_media_button import PressMediaButton
from descpy_api.application.audio.start_audio import StartAudio
from descpy_api.application.audio.stop_audio import StopAudio
from descpy_api.domain.audio.ports import AudioChanges

router = APIRouter(
    tags=["audio"], dependencies=[Depends(reject_web_pages)], responses=WEB_PAGE_RESPONSES
)


@router.post(
    "/audio/start",
    status_code=status.HTTP_202_ACCEPTED,
    response_class=Response,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ToolErrorResponse,
            "description": "The device has an Android version older than 11",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "The device didn't answer",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "scrcpy or adb is unavailable",
        },
    },
)
async def start_audio(
    request: AudioRequest, start: Annotated[StartAudio, Depends(provide_start_audio)]
) -> Response:
    """Play the sound of a device on this computer, without a window.

    202 doesn't mean that it plays. Follow `GET /devices/{serial}/audio/events` for that.
    """
    await start.execute(request.serial)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/audio/stop", status_code=status.HTTP_204_NO_CONTENT)
async def stop_audio(
    request: AudioRequest, stop: Annotated[StopAudio, Depends(provide_stop_audio)]
) -> None:
    """Turn the sound of a device off. It goes on while an open window plays it."""
    stop.execute(request.serial)


@router.post(
    "/audio/button",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ToolErrorResponse,
            "description": "The sound of the device isn't on",
        },
        status.HTTP_502_BAD_GATEWAY: {
            "model": ToolErrorResponse,
            "description": "The press may not have reached the device, and isn't repeated",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ToolErrorResponse,
            "description": "adb is unavailable",
        },
    },
)
async def press_media_button(
    request: MediaButtonRequest,
    press: Annotated[PressMediaButton, Depends(provide_press_media_button)],
) -> None:
    """Press a button for the app that plays on the device, as a headset would."""
    await press.execute(request.serial, request.button)


async def open_audio_feed(
    serial: DeviceSerial, follow: Annotated[FollowAudio, Depends(provide_follow_audio)]
) -> AsyncIterator[AudioChanges]:
    """Follow the sound until the client leaves, which also ends asking what plays."""
    feed = follow.execute(serial)
    try:
        yield feed
    finally:
        feed.close()


@router.get("/devices/{serial}/audio/events", response_class=EventSourceResponse)
async def stream_audio(
    feed: Annotated[AudioChanges, Depends(open_audio_feed)],
) -> AsyncIterable[AudioResponse]:
    """Send the state of the sound now and again after every change, as server-sent events.

    While the sound plays, an open stream makes the sidecar ask the device about once a second
    what plays. The stream ends when the sidecar stops.
    """
    with end_on_shutdown(feed.close):
        while (update := await feed.next()) is not None:
            yield AudioResponse.of(update)
