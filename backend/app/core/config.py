from __future__ import annotations

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "Zippto Night Owl Intelligence API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    SCHEMA_VERSION: str = "2026.12.phase9"
    API_PREFIX: str = "/api"

    DATABASE_URL: str = ""
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    ALLOW_SQLITE_FALLBACK: bool = False

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    MAX_REQUEST_BYTES: int = 65536
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 60
    EXPENSIVE_RATE_LIMIT_PER_MINUTE: int = 20

    # Optional AI Provider settings (OpenAI-compatible; empty key -> deterministic mode)
    AI_PROVIDER: str = "none"
    AI_MODEL: str = "gpt-4o-mini"
    AI_BASE_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str = ""
    AI_TIMEOUT_SECONDS: int = 20
    AI_MAX_TOKENS: int = 700

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), ".env"],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def active_environment(self) -> str:
        if self.APP_ENV and self.APP_ENV != "development":
            return self.APP_ENV.lower().strip()
        return self.ENVIRONMENT.lower().strip()

    @property
    def is_production(self) -> bool:
        return self.active_environment == "production"

    @property
    def effective_database_url(self) -> str:
        raw = (self.DATABASE_URL or "").strip()
        if not raw:
            if self.is_production:
                return ""
            return "postgresql+psycopg2://postgres:postgres@localhost:5432/zippto_night_owl"
        if raw.startswith("postgres://"):
            return "postgresql+psycopg2://" + raw[len("postgres://"):]
        if raw.startswith("postgresql://") and "+psycopg2" not in raw:
            return "postgresql+psycopg2://" + raw[len("postgresql://"):]
        return raw

    @property
    def sqlite_fallback_allowed(self) -> bool:
        # Strict source control: SQLite fallback is NEVER permitted in production
        if self.is_production:
            return False
        return bool(self.ALLOW_SQLITE_FALLBACK)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def validate_startup(self) -> None:
        if self.is_production:
            if not (self.DATABASE_URL or "").strip():
                raise RuntimeError("Production startup blocked: DATABASE_URL environment variable is required.")
            if not self.effective_database_url.startswith("postgresql"):
                raise RuntimeError("Production startup blocked: DATABASE_URL must target PostgreSQL.")


settings = Settings()
