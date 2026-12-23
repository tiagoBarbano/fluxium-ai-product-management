# SDD: REQ-MVP-007
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.features.readiness.domain.entities import DIMENSION_WEIGHTS


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FLUXIUM_",
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "Fluxium AI Product Management API"
    environment: str = Field(default="local", min_length=1)
    api_prefix: str = "/api/v1"
    cors_allowed_origins: str = "http://localhost:3000"
    mongo_uri: str = "mongodb://localhost:27017/?replicaSet=rs0"
    mongo_database: str = "fluxium"
    redis_url: str = "redis://:redis1234@localhost:6379/0"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = ""
    # SDD: REQ-AI-007, NFR-AI-001 (decisão D12) — chave-mestra Fernet da api_key dos
    # provedores de IA; fora do banco e do compose versionado; sem default (fail-closed).
    ai_keys_secret: str = ""
    default_workspace_id: str = ""
    identity_jwt_secret: str = ""
    identity_jwt_algorithm: str = "HS256"
    identity_jwt_private_key: str = ""
    identity_jwt_public_key: str = ""
    identity_jwt_key_id: str = "fluxium-internal"
    identity_jwt_issuer: str = ""
    identity_jwt_audience: str = ""
    identity_access_token_ttl_seconds: int = Field(default=7200, ge=60)
    identity_refresh_token_ttl_seconds: int = Field(default=0, ge=0)
    readiness_min_score: float = Field(default=70.0, ge=0, le=100)
    readiness_dimension_weights: dict[str, float] | None = None

    @model_validator(mode="after")
    def validate_readiness_dimension_weights(self) -> "Settings":
        if self.readiness_dimension_weights is None:
            return self
        if set(self.readiness_dimension_weights) != set(DIMENSION_WEIGHTS):
            raise ValueError(
                "readiness_dimension_weights must define exactly the dimensions: "
                + ", ".join(sorted(DIMENSION_WEIGHTS))
            )
        if any(not 0 < weight <= 1 for weight in self.readiness_dimension_weights.values()):
            raise ValueError("readiness_dimension_weights values must be in (0, 1]")
        if abs(sum(self.readiness_dimension_weights.values()) - 1.0) > 1e-6:
            raise ValueError("readiness_dimension_weights must sum to 1")
        return self

    @property
    def effective_readiness_dimension_weights(self) -> dict[str, float]:
        return dict(self.readiness_dimension_weights or DIMENSION_WEIGHTS)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
