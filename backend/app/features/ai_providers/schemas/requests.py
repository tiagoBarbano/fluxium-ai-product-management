# SDD: REQ-AI-002, REQ-AI-003
from pydantic import BaseModel, Field


class CreateAIProviderRequest(BaseModel):
    # SDD: REQ-AI-002 — kind ∈ enumerados (decisão D2; validação no
    # `validation.validate_kind`); model livre, sem allowlist (RN-AI-003/decisão
    # D8); api_key obrigatória para todos os kinds (RN-AI-002/A-10 — validação de
    # formato no `validation.validate_api_key`).
    name: str = Field(min_length=1, max_length=100)
    kind: str = Field(min_length=1)
    base_url: str = Field(min_length=1, max_length=2048)
    model: str = Field(min_length=1, max_length=200)
    # Sem `min_length` no schema: api_key vazia é rejeitada com erro tipado
    # (422) pela validação de domínio (RN-AI-002/A-10), não por ValidationError
    # do framework.
    api_key: str = Field(max_length=512)
    active: bool = True


class UpdateAIProviderRequest(BaseModel):
    # SDD: REQ-AI-003 — campos opcionais; reativação via alteração de situação.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    base_url: str | None = Field(default=None, min_length=1, max_length=2048)
    model: str | None = Field(default=None, min_length=1, max_length=200)
    api_key: str | None = Field(default=None, max_length=512)
    active: bool | None = None