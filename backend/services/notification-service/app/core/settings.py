from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CorterieAI Notification Service"
    environment: str = "development"
    service_port: int = 8007
    database_url: str
    worker_poll_seconds: int = Field(default=5, ge=1, le=60)
    worker_batch_size: int = Field(default=5, ge=1, le=20)
    allow_insecure_local_service_calls: bool = False
    identity_token_sha256: SecretStr | None = None
    identity_previous_token_sha256: SecretStr | None = None
    
    ses_enabled: bool = False
    aws_region: str | None = None
    ses_sender_email: str | None = None
    ses_configuration_set: str | None = None
    ses_connect_timeout_seconds: float = Field(default=3, ge=0.1, le=10)
    ses_read_timeout_seconds: float = Field(default=3, ge=0.1, le=10)
    identity_material_enabled: bool = False
    identity_material_url: str | None = None
    identity_material_token: SecretStr | None = None
    identity_material_timeout_seconds: float = Field(default=5, ge=0.1, le=10)
    allow_insecure_local_material_calls: bool = False
    
    wedding_token_sha256: SecretStr | None = None
    wedding_previous_token_sha256: SecretStr | None = None

    wedding_material_enabled: bool = False
    wedding_material_url: str | None = None
    wedding_material_token: SecretStr | None = None
    wedding_material_timeout_seconds: int = 10

    guest_token_sha256: SecretStr | None = None
    guest_previous_token_sha256: SecretStr | None = None
    guest_material_enabled: bool = False
    guest_material_url: str | None = None
    guest_material_token: SecretStr | None = None
    guest_material_timeout_seconds: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
