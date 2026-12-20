from fastapi import FastAPI

from descpy_api.api.errors import add_error_handlers
from descpy_api.api.routers import devices, events, features, health, scrcpy, sessions, templates
from descpy_api.api.shutdown import end_streams_on_shutdown

app = FastAPI(lifespan=end_streams_on_shutdown)
add_error_handlers(app)
for module in (health, devices, scrcpy, features, templates, sessions, events):
    app.include_router(module.router)
