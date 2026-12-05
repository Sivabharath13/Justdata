from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENGINE_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENGINE_ROOT / ".env", extra="ignore")

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_database: str = "justdata"
    db_username: str = ""
    db_password: SecretStr = SecretStr("")

    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
