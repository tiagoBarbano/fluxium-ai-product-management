# SDD: NFR-MVP-008
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from .domain.entities import AIGenerationCommand, ProviderGeneration


class AIProvider(Protocol):
    name: str

    async def generate(self, command: AIGenerationCommand) -> ProviderGeneration:
        """Generate a provider response for a gateway command."""


# SDD: REQ-AI-006, A-1 (aditivo — AIProvider permanece o contrato estável,
# NFR-MVP-008). O resolver é construído uma vez (repositórios + registry) e resolve o
# provedor a cada operação a partir do tenant (sem cache de seleção — SEC-007/A-8/R-4).
class ProviderResolver(Protocol):
    async def resolve(self, tenant_id: str) -> AIProvider:
        """Resolve the active provider for a tenant at operation time."""


# SDD: REQ-AI-010, RN-AI-006, decisão A-7 (aditivo — AIProvider permanece o
# contrato estável, NFR-MVP-008). Gravador de uso por operação de IA, injetado no
# gateway; a escrita é best-effort (falha de gravação não derruba a operação).
class UsageRecorder(Protocol):
    async def record_operation(
        self,
        *,
        tenant_id: str,
        provider: str,
        model: str,
        operation: str,
        correlation_id: str,
        prompt_tokens: int | None,
        completion_tokens: int | None,
    ) -> None:
        """Record one AI operation usage (tokens + custo, quando houver preço)."""


# Resultados possíveis do teste de conexão (REQ-AI-009/AC-AI-010; sem credencial).
CONNECTION_OK = "ok"
CONNECTION_UNAVAILABLE = "unavailable"
CONNECTION_AUTH_FAILED = "auth_failed"


class ConnectionTester(Protocol):
    async def test_connection(self) -> str:
        """Execute a minimal connectivity check; returns a credential-free reason."""


class AsyncPostClient(Protocol):
    async def post(self, url: str, *, json: dict[str, Any]) -> Any:
        """Execute an asynchronous JSON POST request."""


ProviderFactory = Callable[[], Awaitable[ProviderGeneration]]