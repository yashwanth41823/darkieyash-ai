from logging.config import fileConfig

from alembic import context
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine

from backend.app.core.config import ENV_FILE
from backend.app.database.base import Base

from backend.app import models  # noqa: F401


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    migration_database_url: SecretStr


fileConfig(context.config.config_file_name)

url = MigrationSettings().migration_database_url.get_secret_value()
engine = create_engine(url, hide_parameters=True)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)

    with context.begin_transaction():
        context.run_migrations()