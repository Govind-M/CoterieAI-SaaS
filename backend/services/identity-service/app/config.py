from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CorterieAI Identity Service"
    environment: str = "development"
    service_port: int = 8001
    frontend_origin: str = "http://localhost:5173"
    database_url: str

    jwt_secret: SecretStr
    jwt_issuer: str = "corterieai/identity-service"
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    refresh_cookie_name: str = "corterie_refresh"
    csrf_cookie_name: str = "corterie_csrf"
    csrf_header_name: str = "X-CSRF-Token"

    email_verification_hours: int = Field(default=24, ge=1, le=168)

    notification_service_url: str | None = None
    notification_service_token: SecretStr | None = None
    notification_timeout_seconds: float = Field(default=5, ge=1, le=10)
    allow_insecure_local_notification_calls: bool = False
    
    email_derivation_key_id: str | None = None
    email_derivation_key: SecretStr | None = None
    notification_material_enabled: bool = False
    notification_material_token_sha256: SecretStr | None = None
    notification_material_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_material_calls: bool = False

    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()