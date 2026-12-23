# SDD: REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, NFR-MVP-001
# (isolamento por tenant — decisão D11), SEC-006, SEC-007, SEC-008
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo import ReturnDocument
from pymongo.asynchronous.collection import AsyncCollection

from .domain.entities import AIUsageRecord


class AIProviderRepository:
    """Todas as consultas são sempre filtradas por `tenant_id` (NFR-MVP-001 adaptado — D11)."""

    async def ensure_indexes(self) -> None:
        ...

    async def find_by_tenant(self, tenant_id: str, limit: int) -> list[dict[str, Any]]:
        ...

    async def find_by_id(self, tenant_id: str, provider_id: str) -> dict[str, Any] | None:
        ...

    async def find_by_name(self, tenant_id: str, name: str) -> dict[str, Any] | None:
        ...

    async def find_in_use_provider_id(self, tenant_id: str) -> str | None:
        ...

    async def create(self, document: dict[str, Any]) -> None:
        ...

    async def update_fields(
        self, tenant_id: str, provider_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        ...

    async def select_provider(
        self, tenant_id: str, provider_id: str, actor: str, selected_at: datetime
    ) -> None:
        ...


class MongoAIProviderRepository(AIProviderRepository):
    def __init__(self, providers: AsyncCollection, selections: AsyncCollection) -> None:
        self._providers = providers
        self._selections = selections

    # SDD: REQ-AI-002, RN-AI-001, SEC-007 (plano §1.11) — índices das coleções
    # `ai_providers` (único `tenant_id+name`; `tenant_id+active`) e
    # `ai_provider_selections` (único `tenant_id` — seleção única por tenant).
    # Criados via `scripts/create_feature_indexes.py` (sem hook de startup).
    async def ensure_indexes(self) -> None:
        await self._providers.create_index(
            [("tenant_id", ASCENDING), ("name", ASCENDING)],
            name="ix_ai_providers_tenant_name",
            unique=True,
        )
        await self._providers.create_index(
            [("tenant_id", ASCENDING), ("active", ASCENDING)],
            name="ix_ai_providers_tenant_active",
        )
        await self._selections.create_index(
            [("tenant_id", ASCENDING)],
            name="ix_ai_provider_selections_tenant",
            unique=True,
        )

    # SDD: REQ-AI-001, SEC-006 — listagem tenant-scoped com limite explícito.
    async def find_by_tenant(self, tenant_id: str, limit: int) -> list[dict[str, Any]]:
        cursor = (
            self._providers.find({"tenant_id": tenant_id})
            .sort("created_at", 1)
            .limit(limit)
        )
        return [document async for document in cursor]

    # SDD: REQ-AI-003/004/005, SEC-008 — lookup por id SEMPRE tenant-scoped;
    # ausência (mesmo de outro tenant) → 404 opaco no serviço.
    async def find_by_id(self, tenant_id: str, provider_id: str) -> dict[str, Any] | None:
        return await self._providers.find_one({"tenant_id": tenant_id, "id": provider_id})

    async def find_by_name(self, tenant_id: str, name: str) -> dict[str, Any] | None:
        return await self._providers.find_one({"tenant_id": tenant_id, "name": name})

    async def find_in_use_provider_id(self, tenant_id: str) -> str | None:
        document = await self._selections.find_one(
            {"tenant_id": tenant_id}, {"_id": 0, "provider_id": 1}
        )
        if not document:
            return None
        return str(document.get("provider_id") or "") or None

    async def create(self, document: dict[str, Any]) -> None:
        await self._providers.insert_one(document)

    # SDD: REQ-AI-003 — atualização parcial tenant-scoped (sem exclusão física).
    async def update_fields(
        self, tenant_id: str, provider_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        return await self._providers.find_one_and_update(
            {"tenant_id": tenant_id, "id": provider_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )

    # SDD: REQ-AI-005, RN-AI-001, SEC-007 — seleção ÚNICA por tenant: um documento
    # por tenant em `ai_provider_selections`; `replace_one(..., upsert=True)` é
    # atômico — duas seleções simultâneas não criam dois provedores "em uso"
    # (decisão A-4; sem transação multi-documento).
    async def select_provider(
        self, tenant_id: str, provider_id: str, actor: str, selected_at: datetime
    ) -> None:
        await self._selections.replace_one(
            {"tenant_id": tenant_id},
            {
                "tenant_id": tenant_id,
                "provider_id": provider_id,
                "selected_at": selected_at,
                "selected_by": actor,
            },
            upsert=True,
        )


# SDD: REQ-AI-010, RN-AI-006, premissa H7 (plano §1.6/§1.11) — acesso à tabela de
# preços manual (`ai_model_prices`) e aos registros de uso (`ai_usage_records`).
class MongoAIUsageRepository:
    def __init__(self, prices: AsyncCollection, usage: AsyncCollection) -> None:
        self._prices = prices
        self._usage = usage

    # SDD: plano §1.11 — `ai_model_prices` único por `model + provider_kind`;
    # `ai_usage_records` indexado para consulta por tenant/tempo e por
    # provedor/modelo (RN-AI-006/QO-001).
    async def ensure_indexes(self) -> None:
        await self._prices.create_index(
            [("model", ASCENDING), ("provider_kind", ASCENDING)],
            name="ix_ai_model_prices_model_provider_kind",
            unique=True,
        )
        await self._usage.create_index(
            [("tenant_id", ASCENDING), ("created_at", DESCENDING)],
            name="ix_ai_usage_records_tenant_created_at",
        )
        await self._usage.create_index(
            [("provider", ASCENDING), ("model", ASCENDING)],
            name="ix_ai_usage_records_provider_model",
        )

    async def find_price(self, model: str, provider_kind: str) -> dict[str, Any] | None:
        return await self._prices.find_one({"model": model, "provider_kind": provider_kind})

    async def insert_usage(self, document: dict[str, Any]) -> None:
        await self._usage.insert_one(document)


def estimate_cost(
    price: dict[str, Any] | None,
    prompt_tokens: int | None,
    completion_tokens: int | None,
) -> tuple[float | None, str | None]:
    # SDD: RN-AI-006 — custo estimado SOMENTE com preço do modelo na tabela e
    # tokens medidos; sem preço conhecido, `cost_estimated = None` e
    # `price_source = None` (a superfície de consulta exibe tokens + "custo
    # indisponível" — nunca estima com dado inventado, RN-002 da `mvp`).
    if price is None:
        return None, None
    if prompt_tokens is None and completion_tokens is None:
        return None, None
    try:
        input_price = float(price.get("input_price_per_mtok") or 0.0)
        output_price = float(price.get("output_price_per_mtok") or 0.0)
    except (TypeError, ValueError):
        return None, None
    cost = ((prompt_tokens or 0) * input_price + (completion_tokens or 0) * output_price) / 1_000_000
    return cost, "table"


# SDD: REQ-AI-010, RN-AI-006, decisão A-7 (plano §1.6/§5.2) — gravador de uso
# injetado no gateway; a escrita é best-effort (a proteção try/except que impede
# que a falha derrube a operação de IA pertence ao chamador — `AIGatewayService`).
class MongoAIUsageRecorder:
    def __init__(self, repository: MongoAIUsageRepository) -> None:
        self._repository = repository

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
        price = await self._repository.find_price(model, provider)
        cost_estimated, price_source = estimate_cost(price, prompt_tokens, completion_tokens)
        record = AIUsageRecord(
            tenant_id=tenant_id,
            provider=provider,
            model=model,
            operation=operation,
            correlation_id=correlation_id or None,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_estimated=cost_estimated,
            price_source=price_source,
            created_at=datetime.now(UTC),
        )
        await self._repository.insert_usage(asdict(record))