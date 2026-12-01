from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "Biznes Boshqaruv"
    environment: str = "development"
    debug: bool = True
    secret_key: str = Field(..., min_length=32)
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    timezone: str = "Asia/Tashkent"

    # Database
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "biznes"
    postgres_user: str = "biznes"
    postgres_password: str = "biznes_secret"

    # Redis
    redis_url: str = "redis://redis:6379/0"

    # Event model
    event_time_tolerance_minutes: int = 5
    event_time_max_drift_hours: int = 24
    
    telegram_bot_token: str = ""
    telegram_webhook_url: str = ""

    company_phone: str = "+998 XX XXX XX XX"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()