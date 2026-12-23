from typing import Any

from pydantic import BaseModel, Field


# SDD: REQ-AI-010 (extensão aditiva; premissa H7) — uso por operação propagado pelo
# gateway. Fica FORA da serialização por decisão registrada: NFR-MVP-010 (a asserção
# exata de `model_dump()` em `test_service.py` não pode ser alterada) e SEC-010(b)
# (superfície de consulta de uso fora da API nesta entrega). O consumo interno/registro
# em `ai_usage_records` pertence ao passo 6.
class ProviderUsageResponse(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class AIGenerationResponse(BaseModel):
    result: Any
    confidence: float = Field(ge=0.0, le=1.0)
    missing_information: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    provider: str
    model: str
    prompt_version: str
    context_version: str
    usage: ProviderUsageResponse | None = Field(default=None, exclude=True)