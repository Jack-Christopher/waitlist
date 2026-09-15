from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    secret_key: str = "change-me-in-production"
    database_url: str = "sqlite:///./waitlist.db"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    host_email: str = "host@localhost"
    host_password: str = "changeme"
    restaurant_slug: str = "demo"
    restaurant_name: str = "Casa Demo"
    restaurant_timezone: str = "America/Lima"

    whatsapp_check_enabled: bool = False
    join_max_per_device_hour: int = 3
    join_max_per_ip_hour: int = 3
    call_timeout_seconds: int = 600
    login_max_attempts: int = 10
    login_window_minutes: int = 15
    jwt_expire_minutes: int = 480

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
