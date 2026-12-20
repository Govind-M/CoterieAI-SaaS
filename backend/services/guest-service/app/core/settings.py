from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CoterieAI Guest Service"
    environment: str = "development"
    service_port: int = Field(default=8005, ge=1, le=65535)
    frontend_origin: str = "http://localhost:5173"

    database_url: str
    migration_database_url: str | None = None

    identity_service_url: str
    identity_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    allow_insecure_local_identity_calls: bool = False

    wedding_service_url: str
    wedding_authorization_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    wedding_authorization_token: SecretStr | None = None
    allow_insecure_local_wedding_authorization_calls: bool = False

    planning_service_url: str
    planning_event_validation_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    planning_event_validation_token: SecretStr | None = None
    allow_insecure_local_planning_event_validation_calls: bool = False

    invitation_enabled: bool = False
    invitation_hmac_current_key: SecretStr | None = None
    invitation_hmac_previous_key: SecretStr | None = None
    invitation_delivery_enabled: bool = False
    invitation_delivery_poll_seconds: int = Field(default=5, ge=1, le=60)
    invitation_delivery_batch_size: int = Field(default=10, ge=1, le=50)
    notification_service_url: str | None = None
    notification_service_token: SecretStr | None = None
    notification_service_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    allow_insecure_local_notification_calls: bool = False

    invitation_material_enabled: bool = False
    invitation_material_token_sha256: SecretStr | None = None
    invitation_material_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_material_calls: bool = False

    public_rsvp_enabled: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
