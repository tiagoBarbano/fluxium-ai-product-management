# SDD: REQ-AI-001, REQ-AI-008, REQ-AI-009
from datetime import datetime

from pydantic import BaseModel


class AIProviderResponse(BaseModel):
    # SDD: REQ-AI-008, NFR-AI-002, NFR-MVP-005 — a `api_key` NUNCA aparece em
    # claro; apenas o masking `api_key_masked` (ex.: `sk-***`).
    id: str
    name: str
    kind: str
    base_url: str
    model: str
    active: bool
    in_use: bool
    api_key_masked: str
    created_at: datetime
    updated_at: datetime
    created_by: str
    updated_by: str


class TestConnectionResponse(BaseModel):
    # SDD: REQ-AI-009 — sucesso/falha com motivo sem credencial.
    ok: bool
    reason: str