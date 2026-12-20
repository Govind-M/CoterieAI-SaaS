from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CorterieAI Wedding Service"
    environment: str = "development"
    service_port: int = Field(default=8002, ge=1, le=65535)
    frontend_origin: str = "http://localhost:5173"

    database_url: str

    identity_service_url: str
    identity_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    allow_insecure_local_identity_calls: bool = False

    planning_authorization_enabled: bool = False
    planning_authorization_token_sha256: SecretStr | None = None
    planning_authorization_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_planning_authorization_calls: bool = False

    guest_authorization_enabled: bool = False
    guest_authorization_token_sha256: SecretStr | None = None
    guest_authorization_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_guest_authorization_calls: bool = False

    organiser_invitations_enabled: bool = False

    invitation_key_id: str = "v1"
    invitation_derivation_key: SecretStr
    invitation_previous_key_id: str | None = None
    invitation_previous_derivation_key: SecretStr | None = None

    invitation_material_enabled: bool = False
    invitation_material_token_sha256: SecretStr | None = None
    invitation_material_previous_token_sha256: SecretStr | None = None
    allow_insecure_local_material_calls: bool = False

    invitation_delivery_enabled: bool = False
    notification_service_url: str | None = None
    notification_service_token: SecretStr | None = None
    notification_service_timeout_seconds: int = 10
    invitation_delivery_poll_seconds: int = 2
    invitation_delivery_batch_size: int = 10
    allow_insecure_local_notification_calls: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
