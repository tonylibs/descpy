from fastapi import FastAPI

from descpy_api.routers.devices import router as devices_router
from descpy_api.routers.errors import add_tool_error_handlers
from descpy_api.routers.health import router as health_router
from descpy_api.routers.poc import router as poc_router
from descpy_api.routers.scrcpy import router as scrcpy_router
from descpy_api.shutdown import end_streams_on_shutdown

app = FastAPI(lifespan=end_streams_on_shutdown)
add_tool_error_handlers(app)
app.include_router(health_router)
app.include_router(devices_router)
app.include_router(scrcpy_router)
app.include_router(poc_router)
