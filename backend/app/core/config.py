from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Darkiey AI"
    app_env: Literal["development", "production"] = "development"


settings = Settings()