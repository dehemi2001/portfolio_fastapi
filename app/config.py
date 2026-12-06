from pathlib import Path
from urllib.parse import quote_plus

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Portfolio FastAPI"
    ENVIRONMENT: str = "development"  # "development" (SQLite) or "production" (PostgreSQL)

    # Optional explicit DATABASE_URL override. If unset:
    # - development -> SQLite (portfolio.db)
    # - production  -> PostgreSQL built from DB_* settings below
    DATABASE_URL: str = ""
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 5432
    DB_NAME: str = "portfolio_fastapi"
    DB_USER: str = "master"
    DB_PASSWORD: str = ""

    SECRET_KEY: str = "dev-secret-key-change-in-production"
    COOKIE_SECURE: bool | None = None
    DEFAULT_USERNAME: str = "dehemi"

    ADMIN_USERNAME: str = "dehemi"
    ADMIN_PASSWORD: str = "changeme123"
    ADMIN_EMAIL: str = "dp.dehemisuvipul@gmail.com"

    MEDIA_ROOT: Path = BASE_DIR / "media"
    MEDIA_URL: str = "/media"
    STATIC_DIR: Path = BASE_DIR / "static"
    TEMPLATES_DIR: Path = BASE_DIR / "templates"

    SESSION_COOKIE_NAME: str = "portfolio_admin_session"
    SESSION_MAX_AGE: int = 60 * 60 * 24 * 7  # 7 days
    API_TOKEN_MAX_AGE: int = 60 * 60 * 24  # 24 hours

    @model_validator(mode="after")
    def _resolve_database_url(self) -> "Settings":
        if not self.DATABASE_URL.strip():
            if self.ENVIRONMENT.lower() == "production":
                user = quote_plus(self.DB_USER)
                password = quote_plus(self.DB_PASSWORD)
                self.DATABASE_URL = (
                    f"postgresql+psycopg://{user}:{password}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
                )
            else:
                self.DATABASE_URL = f"sqlite:///{(BASE_DIR / 'portfolio.db').as_posix()}"
        return self

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return self.COOKIE_SECURE
        return self.is_production


settings = Settings()
