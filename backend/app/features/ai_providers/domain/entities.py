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


# SDD: REQ-AI-010, RN-AI-006, premissa H7 (plano §1.6/§1.11) — tabela de preços
# manual do piloto: atualização manual (seed/runbook), índice único por
# `model + provider_kind`. Preços em USD por milhão de tokens (mtok).
@dataclass(frozen=True, slots=True)
class AIModelPrice:
    model: str
    provider_kind: str
    input_price_per_mtok: float
    output_price_per_mtok: float
    updated_at: datetime
    updated_by: str


# SDD: REQ-AI-010, RN-AI-006, NFR-MVP-007 (plano §1.6/§1.11) — um documento por
# operação de IA em `ai_usage_records`. `cost_estimated`/`price_source` somente
# com preço conhecido na tabela (RN-AI-006 — nunca estima com dado inventado);
# `correlation_id` associa o registro à operação (NFR-MVP-007).
@dataclass(frozen=True, slots=True)
class AIUsageRecord:
    tenant_id: str
    provider: str
    model: str
    operation: str
    correlation_id: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_estimated: float | None
    price_source: str | None  # "table" | None
    created_at: datetime