# SDD: REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, REQ-AI-007, REQ-AI-008
class AIProviderServiceError(Exception):
    """Base dos erros tipados da gestão de provedores de IA (plano §1.1)."""

    status_code: int = 500
    title: str = "AI provider error"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class AIProviderNotFoundError(AIProviderServiceError):
    # SDD: REQ-AI-003, SEC-008 — 404 opaco (não 403): lookup tenant-scoped por id
    # não revela a existência de recurso de outro tenant.
    status_code = 404
    title = "AI provider not found"

    def __init__(self, detail: str = "AI provider not found") -> None:
        super().__init__(detail)


class AIProviderDuplicateNameError(AIProviderServiceError):
    # SDD: REQ-AI-002 — nome único por tenant (índice único tenant_id + name).
    status_code = 409
    title = "AI provider conflict"

    def __init__(self, detail: str = "An AI provider with this name already exists") -> None:
        super().__init__(detail)


class AIProviderValidationError(AIProviderServiceError):
    # SDD: REQ-AI-002/003 — kind inválido, base_url inválida (SEC-001/SEC-002).
    status_code = 422
    title = "AI provider validation error"


class AIProviderInvalidKeyError(AIProviderServiceError):
    # SDD: REQ-AI-002, RN-AI-002, A-10 — api_key obrigatória para todos os kinds,
    # com mínimo comum (não vazia após trim, ≤ 512 chars, sem whitespace interna).
    status_code = 422
    title = "AI provider API key error"


class AIProviderNotActiveError(AIProviderServiceError):
    # SDD: REQ-AI-005, RN-AI-004 — seleção de provedor inativo é rejeitada (409);
    # o tenant precisa selecionar outro provedor ativo.
    status_code = 409
    title = "AI provider not active"

    def __init__(self, detail: str = "The AI provider is not active") -> None:
        super().__init__(detail)