from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENGINE_ROOT = Path(__file__).resolve().parent.parent
DEV_ENVIRONMENTS = frozenset({"local", "testing"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENGINE_ROOT / ".env", extra="ignore")

    # Defaults to production so dev-only job types (noop) are off unless .env says otherwise.
    app_env: str = "production"

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_database: str = "justdata"
    db_username: str = ""
    db_password: SecretStr = SecretStr("")

    # Job queue (ADR 001)
    job_lease_seconds: int = 120
    job_heartbeat_seconds: int = 15
    job_max_attempts: int = 3
    job_poll_min_ms: int = 500
    job_poll_max_ms: int = 5000

    # Laravel's private disk; datasets.file_path is relative to it.
    upload_root: Path = ENGINE_ROOT.parent / "web" / "storage" / "app" / "private"
    max_rows: int = 1_000_000

    # LLM brain over an OpenAI-compatible API. Empty key -> rule-based pipeline only.
    llm_provider: str = "openrouter"  # openrouter | gemini
    llm_base_url: str = ""  # optional override of the provider's URL
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_timeout_seconds: float = 90
    llm_max_steps: int = 12
    llm_max_tokens: int = 4096  # per reply; providers reserve credit for this many
    # Same value as web/.env: decrypts the API keys users save on the Settings page.
    llm_settings_key: SecretStr = SecretStr("")

    # Sandbox for LLM-written Python (separate process, no network, limits).
    sandbox_timeout_seconds: int = 20
    sandbox_memory_mb: int = 1024

    @property
    def is_dev(self) -> bool:
        return self.app_env in DEV_ENVIRONMENTS


@lru_cache
def get_settings() -> Settings:
    return Settings()
