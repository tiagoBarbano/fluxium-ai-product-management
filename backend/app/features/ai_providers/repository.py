# SDD: REQ-AI-001, REQ-AI-002, REQ-AI-003, REQ-AI-004, REQ-AI-005, NFR-MVP-001
# (isolamento por tenant — decisão D11), SEC-006, SEC-007, SEC-008
from datetime import datetime
from typing import Any

from pymongo import ReturnDocument
from pymongo.asynchronous.collection import AsyncCollection


class AIProviderRepository:
    """Todas as consultas são sempre filtradas por `tenant_id` (NFR-MVP-001 adaptado — D11)."""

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