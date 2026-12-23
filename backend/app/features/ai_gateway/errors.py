from typing import Any


class AIProviderError(RuntimeError):
    def __init__(self, provider: str, message: str, manual_content: Any = None) -> None:
        super().__init__(message)
        self.provider = provider
        self.manual_content = manual_content


class AIProviderTimeoutError(AIProviderError):
    """Raised when a provider does not answer within its configured timeout."""


# SDD: REQ-AI-005, RN-AI-001/RN-AI-004 (A-1/§1.7) — tenant sem seleção de provedor ou
# com o provedor selecionado inativo; falha tipada sem fallback (a operação manual
# REQ-MVP-010 permanece disponível). A mensagem não revela dados de outro tenant.
class AIProviderNotActiveError(AIProviderError):
    def __init__(self, tenant_id: str, manual_content: Any = None) -> None:
        super().__init__(
            "ai-gateway",
            "No active AI provider selected for this tenant",
            manual_content=manual_content,
        )
        self.tenant_id = tenant_id