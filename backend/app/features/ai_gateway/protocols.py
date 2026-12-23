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