from fastapi import FastAPI

from descpy_api.api.errors import add_error_handlers
from descpy_api.api.lifespan import lifespan
from descpy_api.api.routers import (
    apps,
    audio,
    camera,
    devices,
    dex,
    events,
    health,
    mirror,
    scrcpy,
    sessions,
    templates,
)

app = FastAPI(lifespan=lifespan)
add_error_handlers(app)
for module in (
    health,
    devices,
    apps,
    scrcpy,
    mirror,
    dex,
    camera,
    audio,
    templates,
    sessions,
    events,
):
    app.include_router(module.router)
