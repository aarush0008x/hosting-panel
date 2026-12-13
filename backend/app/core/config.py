"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Configurable neutral product identity (UNDECIDED final brand)
    APP_NAME: str = "Hosting Panel"
    APP_TAGLINE: str = "Multi-Server Hosting Control Plane"
    APP_VERSION: str = "0.2.0"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    SUPPORT_EMAIL: str = "support@example.invalid"

    # Security & Cookies
    SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-minimum-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None
    CSRF_COOKIE_NAME: str = "panel_csrf_token"
    ACCESS_COOKIE_NAME: str = "panel_access_token"
    REFRESH_COOKIE_NAME: str = "panel_refresh_token"
    MFA_ISSUER_NAME: str = "Hosting Panel"

    # Database
    DATABASE_URL: str = "sqlite:///./var/panel_dev.db"

    # Sandboxed Storage Paths
    HOSTING_ROOT: str = "./var/hosting"
    BACKUP_ROOT: str = "./var/backups"
    KEYS_ROOT: str = "./var/keys"

    # Agent Protocol
    AGENT_ENROLLMENT_TTL_MINUTES: int = 15
    AGENT_HEARTBEAT_TIMEOUT_SECONDS: int = 180
    AGENT_REPLAY_WINDOW_SECONDS: int = 300

    # External Infrastructure Integrations (optional; empty = unconfigured)
    MYSQL_HOST: str = ""
    MYSQL_PORT: int = 3306
    MYSQL_ADMIN_USER: str = ""
    MYSQL_ADMIN_PASSWORD: str = ""

    ACME_EMAIL: str = ""
    ACME_WEBROOT: str = ""
    ACME_STAGING: bool = True

    # Billing & Licensing
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    PAYMENT_WEBHOOK_SECRET: str = ""
    DEFAULT_TAX_RATE_PERCENT: float = 0.0
    LICENSE_PRIVATE_KEY_PATH: str = "./var/keys/license_ed25519.pem"
    LICENSE_PUBLIC_KEY_PATH: str = "./var/keys/license_ed25519.pub"
    LICENSE_GRACE_PERIOD_HOURS: int = 72

    # Redis & Celery
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    CELERY_BROKER_URL: str = "redis://127.0.0.1:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://127.0.0.1:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = True

    # CORS & Frontend
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    FRONTEND_URL: str = "http://localhost:3000"

    # Auth & Rate limiting
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 240
    AUTH_RATE_LIMIT_PER_MINUTE: int = 30

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"

    @field_validator("COOKIE_DOMAIN", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    def ensure_local_dirs(self) -> None:
        if self.is_sqlite and ":///" in self.DATABASE_URL:
            db_path = self.DATABASE_URL.split(":///", 1)[1]
            if db_path and db_path != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        for attr in ("HOSTING_ROOT", "BACKUP_ROOT", "KEYS_ROOT"):
            Path(getattr(self, attr)).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_local_dirs()
    return settings
