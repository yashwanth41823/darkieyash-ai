from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Darkiey AI"
    app_env: Literal["development", "production"]
    database_url: SecretStr = Field(min_length=1)
    secret_key: SecretStr = Field(min_length=32)
    storage_dir: Path = ENV_FILE.parent / "storage"
    max_upload_bytes: int = 5 * 1024 * 1024
    clamav_host: str = "127.0.0.1"
    clamav_port: int = 3310


settings = Settings()