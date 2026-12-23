from typing import Any

from pydantic import BaseModel, Field


class AIGenerationRequest(BaseModel):
    task: str = Field(min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    prompt_version: str = Field(min_length=1)
    context_version: str = Field(min_length=1)
    language: str = Field(default="pt-BR", min_length=2, max_length=20)
    manual_content: Any = None
    # SDD: REQ-AI-011, A-1 (extensão aditiva — default vazio preserva os contratos
    # existentes; consumidores preenchem com o tenant do job/requisição no passo 6).
    tenant_id: str = ""
    # SDD: REQ-AI-010, NFR-MVP-007 (extensão aditiva — associa o registro de uso em
    # `ai_usage_records` à operação; preenchido pelo worker com o correlation_id do
    # job ou pelo contexto da requisição HTTP).
    correlation_id: str = ""