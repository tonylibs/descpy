from pydantic import BaseModel


class ScrcpyVersionResponse(BaseModel):
    version: str
    path: str
