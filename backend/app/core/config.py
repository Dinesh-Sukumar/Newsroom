from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator


# Services are started with ``backend/`` as their working directory, while the
# local deployment configuration belongs at the repository root.  An absolute
# path keeps CLI, Uvicorn, tests, and Windows service launches on one database.
REPOSITORY_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPOSITORY_ENV, extra="ignore")
    app_name: str = "Hyperlocal News Engine"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://news:news@postgres:5432/news"
    redis_url: str = "redis://redis:6379/0"
    jwt_secret: str = ""
    access_token_minutes: int = 15
    cors_origins: str = "http://localhost:3000"
    newsroom_api_key: str = ""
    collection_enabled: bool = False
    celery_enabled: bool = False

    @model_validator(mode="after")
    def require_secret_outside_development(self):
        if self.environment == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters in production")
        return self


settings = Settings()
