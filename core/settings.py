"""Application settings, read from environment variables and the local .env file."""

from functools import cache
from pathlib import Path
from urllib.parse import quote

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root (core/ lives directly under it). Anchoring paths here means
# commands behave the same whatever directory they are run from.
PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Typed configuration. Environment variables take precedence over .env."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    data_dir: Path = PROJECT_ROOT / "data"

    @property
    def sqlalchemy_url(self) -> str:
        """Same as database_url, telling SQLAlchemy to use the psycopg (v3) driver."""
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    @property
    def database_url(self) -> str:
        """libpq-style connection URL. Contains the password: never log it."""
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password.get_secret_value(), safe="")
        return (
            f"postgresql://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@cache
def get_settings() -> Settings:
    """Load settings once per process and reuse them."""
    return Settings()
