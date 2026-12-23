# SDD: REQ-AI-010, RN-AI-006, AC-AI-011, premissa H7
# Plano §6 (passo 6) — custo estimado SOMENTE com preço na tabela (RN-AI-006):
# com preço → `cost_estimated` calculado + `price_source="table"`; sem preço →
# `cost_estimated=null` (nunca estima com dado inventado — RN-002 da `mvp`).
import pytest

from app.features.ai_providers.repository import (
    MongoAIUsageRecorder,
    estimate_cost,
)


class FakeUsageRepository:
    def __init__(self, price: dict | None = None) -> None:
        self.price = price
        self.inserted: list[dict] = []

    async def find_price(self, model: str, provider_kind: str) -> dict | None:
        return self.price

    async def insert_usage(self, document: dict) -> None:
        self.inserted.append(document)


_PRICE = {"input_price_per_mtok": 3.0, "output_price_per_mtok": 15.0}


# SDD: RN-AI-006 — com preço na tabela e tokens medidos, o custo é calculado
# (tokens × preço / 1_000_000) e marcado como originado da tabela.
def test_estimate_cost_with_price_returns_table_source() -> None:
    cost, price_source = estimate_cost(_PRICE, prompt_tokens=1000, completion_tokens=500)

    assert price_source == "table"
    assert cost == pytest.approx((1000 * 3.0 + 500 * 15.0) / 1_000_000)


# SDD: RN-AI-006 — sem preço na tabela, o custo é indisponível (None); nunca
# se estima com dado inventado.
def test_estimate_cost_without_price_returns_none() -> None:
    assert estimate_cost(None, prompt_tokens=1000, completion_tokens=500) == (None, None)


# SDD: RN-AI-006 — sem tokens medidos não há como estimar, mesmo com preço.
def test_estimate_cost_without_tokens_returns_none() -> None:
    assert estimate_cost(_PRICE, prompt_tokens=None, completion_tokens=None) == (None, None)


# SDD: AC-AI-011 — o gravador insere o documento de uso com custo da tabela e
# correlation_id quando o preço do modelo existe.
@pytest.mark.asyncio
async def test_recorder_inserts_document_with_table_cost() -> None:
    repository = FakeUsageRepository(price=_PRICE)
    recorder = MongoAIUsageRecorder(repository)

    await recorder.record_operation(
        tenant_id="tenant-1",
        provider="ollama",
        model="qwen3:4b-instruct",
        operation="Assess Product Readiness",
        correlation_id="corr-1",
        prompt_tokens=1000,
        completion_tokens=500,
    )

    assert len(repository.inserted) == 1
    document = repository.inserted[0]
    assert document["tenant_id"] == "tenant-1"
    assert document["provider"] == "ollama"
    assert document["model"] == "qwen3:4b-instruct"
    assert document["operation"] == "Assess Product Readiness"
    assert document["correlation_id"] == "corr-1"
    assert document["prompt_tokens"] == 1000
    assert document["completion_tokens"] == 500
    assert document["price_source"] == "table"
    assert document["cost_estimated"] == pytest.approx((1000 * 3.0 + 500 * 15.0) / 1_000_000)


# SDD: RN-AI-006, AC-AI-011 — sem preço na tabela, o registro vai com
# `cost_estimated=None` e `price_source=None` (superfície de consulta exibe
# "custo indisponível"); os tokens permanecem registrados.
@pytest.mark.asyncio
async def test_recorder_inserts_document_without_price_marks_cost_unavailable() -> None:
    repository = FakeUsageRepository(price=None)
    recorder = MongoAIUsageRecorder(repository)

    await recorder.record_operation(
        tenant_id="tenant-1",
        provider="ollama",
        model="modelo-sem-preco",
        operation="Assess Product Readiness",
        correlation_id="corr-2",
        prompt_tokens=100,
        completion_tokens=50,
    )

    document = repository.inserted[0]
    assert document["cost_estimated"] is None
    assert document["price_source"] is None
    assert document["prompt_tokens"] == 100
    assert document["completion_tokens"] == 50