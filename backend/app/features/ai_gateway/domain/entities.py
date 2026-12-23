from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class AIGenerationCommand:
    task: str
    context: dict[str, Any]
    output_schema: dict[str, Any]
    prompt_version: str
    context_version: str
    language: str = "pt-BR"
    manual_content: Any = None
    # SDD: REQ-AI-011, A-1 (extensão aditiva — default preserva os testes existentes,
    # NFR-MVP-010); permite a resolução do provedor por tenant no gateway.
    tenant_id: str = ""


# SDD: REQ-AI-010, RN-AI-006, premissa H7 (extensão aditiva — medição de tokens por
# operação; custo somente com tabela de preços, registrado no passo 6).
@dataclass(frozen=True, slots=True)
class ProviderUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ProviderGeneration:
    result: Any
    provider: str
    model: str
    # SDD: REQ-AI-010 (extensão aditiva — default preserva os testes existentes).
    usage: ProviderUsage | None = None


@dataclass(frozen=True, slots=True)
class AIGenerationResult:
    result: Any
    confidence: float
    missing_information: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    evidence_refs: list[str] = field(default_factory=list)
    provider: str = ""
    model: str = ""
    prompt_version: str = ""
    context_version: str = ""