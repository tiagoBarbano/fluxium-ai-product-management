# SDD: REQ-AI-005, REQ-AI-006, REQ-AI-010, REQ-AI-011, RN-AI-001/RN-AI-004,
# AC-AI-006, AC-AI-011, decisões A-1/A-8 (resolução por operação, sem cache)
import pytest

from app.features.ai_gateway.domain.entities import ProviderGeneration, ProviderUsage
from app.features.ai_gateway.errors import AIProviderNotActiveError
from app.features.ai_gateway.fakes import FakeAIProvider, FakeProviderResolver
from app.features.ai_gateway.schemas.requests import AIGenerationRequest
from app.features.ai_gateway.service import AIGatewayService


def _request(**overrides) -> AIGenerationRequest:
    base = {
        "task": "assess",
        "context": {"problem": "x"},
        "output_schema": {"type": "object"},
        "prompt_version": "p1",
        "context_version": "c1",
        "tenant_id": "tenant-1",
    }
    base.update(overrides)
    return AIGenerationRequest(**base)


# SDD: A-1 — com resolver injetado, o provedor é resolvido a cada operação pelo
# tenant do comando (sem cache de seleção — SEC-007/A-8/R-4).
async def test_generate_resolves_provider_per_operation_by_tenant() -> None:
    provider = FakeAIProvider(ProviderGeneration({"ok": True}, "fake", "fake-model"))
    resolver = FakeProviderResolver(provider)
    service = AIGatewayService(resolver=resolver)

    await service.generate(_request(tenant_id="tenant-1"))
    await service.generate(_request(tenant_id="tenant-2"))

    assert resolver.resolved_tenants == ["tenant-1", "tenant-2"]
    assert len(provider.commands) == 2


# SDD: REQ-AI-005 — comando sem tenant não pode ser resolvido: falha tipada
# (sem fallback; operação manual permanece disponível — RN-AI-001).
async def test_generate_without_tenant_id_fails_typed() -> None:
    resolver = FakeProviderResolver()
    service = AIGatewayService(resolver=resolver)

    with pytest.raises(AIProviderNotActiveError) as error:
        await service.generate(_request(tenant_id=""))

    assert resolver.resolved_tenants == []
    assert error.value.tenant_id == ""


# SDD: RN-AI-004 — erro do resolver (provedor sem seleção/inativo) vira falha
# tipada do gateway, preservando o conteúdo manual.
async def test_resolver_error_is_propagated_as_typed_gateway_error() -> None:
    manual = {"title": "manter"}
    resolver = FakeProviderResolver(error=AIProviderNotActiveError("tenant-1"))
    service = AIGatewayService(resolver=resolver)

    with pytest.raises(AIProviderNotActiveError) as error:
        await service.generate(_request(manual_content=manual))

    assert error.value.tenant_id == "tenant-1"
    assert error.value.manual_content == manual


async def test_unexpected_resolver_error_is_wrapped_typed() -> None:
    resolver = FakeProviderResolver(error=RuntimeError("mongo down"))
    service = AIGatewayService(resolver=resolver)

    with pytest.raises(AIProviderNotActiveError):
        await service.generate(_request())


# SDD: REQ-AI-010/SEC-010 — usage propagado para o objeto de resposta, porém
# fora da serialização padrão (`exclude=True` — consumo em ai_usage_records é
# do passo 6; o `model_dump()` legado permanece inalterado).
async def test_usage_is_propagated_but_excluded_from_serialization() -> None:
    provider = FakeAIProvider(
        ProviderGeneration(
            {"confidence": 0.5},
            "fake",
            "fake-model",
            usage=ProviderUsage(prompt_tokens=10, completion_tokens=5),
        )
    )
    service = AIGatewayService(provider)

    response = await service.generate(_request())

    assert response.usage is not None
    assert response.usage.prompt_tokens == 10
    assert response.usage.completion_tokens == 5
    assert "usage" not in response.model_dump()


# SDD: NFR-MVP-010 — a chamada legada `AIGatewayService(provider)` permanece
# válida (parâmetro resolver é aditivo).
async def test_legacy_provider_path_still_works() -> None:
    provider = FakeAIProvider(ProviderGeneration({"summary": "ok"}, "fake", "m"))
    service = AIGatewayService(provider)

    response = await service.generate(_request(tenant_id="tenant-1"))

    assert response.provider == "fake"
    assert response.model == "m"
    assert response.usage is None