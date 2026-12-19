from functools import lru_cache
from pathlib import Path

import platformdirs
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> Path:
    return platformdirs.user_data_path("descpy", appauthor=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DESCPY_")

    tools_manifest: Path | None = None
    data_dir: Path = Field(default_factory=_default_data_dir)

    @field_validator("data_dir", mode="before")
    @classmethod
    def _ignore_empty_data_dir(cls, value: object) -> object:
        # An empty path would mean the working directory.
        return _default_data_dir() if value == "" else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
