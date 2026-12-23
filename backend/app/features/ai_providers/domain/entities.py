# SDD: REQ-AI-001, REQ-AI-002, REQ-AI-007
from dataclasses import dataclass
from datetime import datetime

PROVIDER_KINDS: tuple[str, ...] = ("ollama", "anthropic", "openai_compatible")


@dataclass(frozen=True, slots=True)
class AIProviderConfig:
    """Cadastro de um provedor de IA do tenant (plano §1.1).

    `api_key_ciphertext` nunca armazena texto claro (REQ-AI-007); a situação
    ATIVO/DESATIVADO é representada por `active` — sem exclusão física
    (RN-AI-007, princípio de arquivamento da `mvp` §18.1.5). `model` é livre,
    sem allowlist (RN-AI-003/decisão D8).
    """

    id: str
    tenant_id: str
    name: str
    kind: str
    base_url: str
    model: str
    api_key_ciphertext: str
    active: bool
    created_at: datetime
    updated_at: datetime
    created_by: str
    updated_by: str