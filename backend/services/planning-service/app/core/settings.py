from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CoterieAI Planning Service"
    environment: str = "development"
    service_port: int = Field(default=8004, ge=1, le=65535)
    frontend_origin: str = "http://localhost:5173"

    database_url: str
    migration_database_url: str | None = None

    identity_service_url: str
    identity_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    allow_insecure_local_identity_calls: bool = False

    wedding_service_url: str
    wedding_authorization_timeout_seconds: float = Field(
        default=5,
        ge=0.1,
        le=10,
    )
    wedding_authorization_token: SecretStr | None = None
    allow_insecure_local_wedding_authorization_calls: bool = False

    guest_event_validation_enabled: bool = False
    guest_event_validation_token_sha256: SecretStr | None = None
    guest_event_validation_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_guest_event_validation_calls: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
