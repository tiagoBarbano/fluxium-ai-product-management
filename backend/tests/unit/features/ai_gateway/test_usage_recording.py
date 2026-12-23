# SDD: REQ-AI-010, RN-AI-006, AC-AI-011, NFR-MVP-007
# Plano §6 (passo 6) — gravação best-effort de uso no gateway (A-7):
# correlation_id da requisição/contexto, omissão quando não há tenant e
# falha de gravação que NÃO derruba a operação de IA.
import pytest

from app.features.ai_gateway.domain.entities import ProviderGeneration, ProviderUsage
from app.features.ai_gateway.fakes import FakeAIProvider, FakeProviderResolver
from app.features.ai_gateway.schemas.requests import AIGenerationRequest
from app.features.ai_gateway.service import AIGatewayService
from app.shared.observability import request_context


class RecordingUsageRecorder:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.records: list[dict] = []

    async def record_operation(self, **kwargs) -> None:
        if self.error is not None:
            raise self.error
        self.records.append(kwargs)


def _generation_with_usage() -> ProviderGeneration:
    return ProviderGeneration(
        {"summary": "clear", "confidence": 0.7},
        "ollama",
        "qwen3:4b-instruct",
        usage=ProviderUsage(prompt_tokens=120, completion_tokens=45),
    )


def _request(**overrides) -> AIGenerationRequest:
    values = {
        "task": "Assess Product Readiness",
        "context_version": "context-1",
        "prompt_version": "prompt-1",
        "tenant_id": "tenant-1",
    }
    values.update(overrides)
    return AIGenerationRequest(**values)


# SDD: AC-AI-011, NFR-MVP-007 — o gateway registra o uso com o correlation_id
# da requisição e os tokens medidos pelo adapter.
@pytest.mark.asyncio
async def test_gateway_records_usage_with_request_correlation_id() -> None:
    provider = FakeAIProvider(_generation_with_usage())
    resolver = FakeProviderResolver(provider)
    recorder = RecordingUsageRecorder()

    response = await AIGatewayService(resolver=resolver, usage_recorder=recorder).generate(
        _request(correlation_id="corr-usage-1")
    )

    assert response.provider == "ollama"
    assert recorder.records == [
        {
            "tenant_id": "tenant-1",
            "provider": "ollama",
            "model": "qwen3:4b-instruct",
            "operation": "Assess Product Readiness",
            "correlation_id": "corr-usage-1",
            "prompt_tokens": 120,
            "completion_tokens": 45,
        }
    ]


# SDD: NFR-MVP-007 — sem correlation_id na requisição, o gateway usa o
# correlation_id do contexto da requisição HTTP.
@pytest.mark.asyncio
async def test_gateway_falls_back_to_request_context_correlation_id() -> None:
    provider = FakeAIProvider(_generation_with_usage())
    resolver = FakeProviderResolver(provider)
    recorder = RecordingUsageRecorder()
    token = request_context._correlation_id.set("corr-from-context")
    try:
        await AIGatewayService(resolver=resolver, usage_recorder=recorder).generate(_request())
    finally:
        request_context._correlation_id.reset(token)

    assert recorder.records[0]["correlation_id"] == "corr-from-context"


# SDD: REQ-AI-010 — caminho legado sem tenant (provider direto, sem resolver):
# nenhum registro de uso é escrito (documento sem tenant_id seria lixo).
@pytest.mark.asyncio
async def test_gateway_skips_usage_recording_without_tenant() -> None:
    provider = FakeAIProvider(_generation_with_usage())
    recorder = RecordingUsageRecorder()

    await AIGatewayService(provider, usage_recorder=recorder).generate(
        _request(tenant_id="")
    )

    assert recorder.records == []


# SDD: AC-AI-011 — falha de gravação de uso NÃO derruba a operação (best-effort,
# A-7): a resposta da geração é preservada mesmo com o gravador quebrado.
@pytest.mark.asyncio
async def test_gateway_usage_failure_does_not_break_generation() -> None:
    provider = FakeAIProvider(_generation_with_usage())
    resolver = FakeProviderResolver(provider)
    recorder = RecordingUsageRecorder(error=RuntimeError("usage write failed"))

    response = await AIGatewayService(resolver=resolver, usage_recorder=recorder).generate(
        _request(correlation_id="corr-usage-2")
    )

    assert response.result == {"summary": "clear", "confidence": 0.7}
    assert recorder.records == []