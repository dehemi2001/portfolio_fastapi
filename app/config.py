from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Portfolio FastAPI"
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'portfolio.db').as_posix()}"
    SECRET_KEY: str = "dev-secret-key-change-in-production"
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


settings = Settings()
