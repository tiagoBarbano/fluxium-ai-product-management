# SDD: NFR-MVP-008, NFR-MVP-010
from .domain.entities import AIGenerationCommand, ProviderGeneration


class FakeAIProvider:
    name = "fake"

    def __init__(self, generation: ProviderGeneration | None = None, error: Exception | None = None) -> None:
        self.generation = generation or ProviderGeneration({"ok": True}, self.name, "fake-model")
        self.error = error
        self.commands: list[AIGenerationCommand] = []

    async def generate(self, command: AIGenerationCommand) -> ProviderGeneration:
        self.commands.append(command)
        if self.error is not None:
            raise self.error
        return self.generation


# SDD: REQ-AI-006, A-1 (fake de teste do resolver por tenant; grava os tenant_ids
# resolvidos e permite simular erro — inclusive AIProviderNotActiveError).
class FakeProviderResolver:
    def __init__(self, provider: FakeAIProvider | None = None, error: Exception | None = None) -> None:
        self.provider = provider or FakeAIProvider()
        self.error = error
        self.resolved_tenants: list[str] = []

    async def resolve(self, tenant_id: str) -> FakeAIProvider:
        self.resolved_tenants.append(tenant_id)
        if self.error is not None:
            raise self.error
        return self.provider