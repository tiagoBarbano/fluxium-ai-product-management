# SDD: REQ-AI-001, REQ-AI-004, REQ-AI-005, REQ-AI-010, REQ-AI-013, SEC-005,
# SEC-007, SEC-008, RN-AI-006, AC-AI-005, AC-AI-008, AC-AI-011
# Integração opt-in (plano §5.1/§6/§7 passo 5): isolamento entre tenants
# (SEC-008), seleção atômica de documento único (SEC-007/R-16/A-4), índices das
# 4 coleções de IA via `scripts/create_feature_indexes.py` (SEM workspaces) e
# persistência de auditoria (REQ-AI-013) + registros de uso (RN-AI-006).
#
# Execução:
#   cd backend && FLUXIUM_RUN_MONGO_INTEGRATION=1 \
#     FLUXIUM_MONGO_URI="mongodb://localhost:27017/?directConnection=true" \
#     .venv/bin/python -m pytest tests/integration/test_ai_providers_mongo.py -q
import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
import pytest_asyncio
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from app.features.ai_providers.crypto import APIKeyCipher
from app.features.ai_providers.errors import AIProviderNotFoundError
from app.features.ai_providers.repository import (
    MongoAIProviderRepository,
    MongoAIUsageRecorder,
    MongoAIUsageRepository,
)
from app.features.ai_providers.schemas.requests import CreateAIProviderRequest
from app.features.ai_providers.service import AIProviderService
from app.shared.audit.repository import MongoAuditRepository
from app.shared.audit.service import AuditService

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("FLUXIUM_RUN_MONGO_INTEGRATION") != "1",
        reason="Set FLUXIUM_RUN_MONGO_INTEGRATION=1 to run MongoDB integration tests",
    ),
]

TEST_MASTER_SECRET = "integration-master-secret-0123456789"
API_KEY = "sk-integration-top-secret-value"
TENANT_A = "tenant-ai-integration-a"
TENANT_B = "tenant-ai-integration-b"


def _now() -> datetime:
    return datetime.now(UTC)


def _mongo_uri() -> str:
    return os.getenv("FLUXIUM_MONGO_URI", "mongodb://localhost:27017/?replicaSet=rs0")


def _create_request(name: str = "ollama-default") -> CreateAIProviderRequest:
    return CreateAIProviderRequest(
        name=name,
        kind="ollama",
        base_url="http://ollama:11434",
        model="qwen3:4b-instruct",
        api_key=API_KEY,
    )


@pytest_asyncio.fixture
async def ai_env():
    database_name = f"fluxium_ai_providers_{uuid4().hex}"
    client = AsyncMongoClient(_mongo_uri())
    database = client[database_name]
    repository = MongoAIProviderRepository(
        providers=database["ai_providers"],
        selections=database["ai_provider_selections"],
    )
    audit_repository = MongoAuditRepository(database["audit_events"])
    service = AIProviderService(
        repository,
        APIKeyCipher(TEST_MASTER_SECRET),
        audit=AuditService(audit_repository),
    )
    try:
        yield repository, service, database
    finally:
        await client.drop_database(database_name)
        await client.close()


# SDD: SEC-008 — isolamento entre tenants: um tenant nunca enxerga provedores
# de outro (listagem scoped; lookup por id de outro tenant → 404 opaco;
# atualização/ativação cruzada impossível). O nome pode ser reutilizado por
# outro tenant (único apenas dentro do tenant).
@pytest.mark.asyncio
async def test_cross_tenant_isolation_against_mongodb(ai_env) -> None:
    repository, service, database = ai_env
    await repository.ensure_indexes()

    created = await service.create_provider(TENANT_A, _create_request(), actor="admin-a")

    # Listagem do tenant B não inclui o provedor do tenant A.
    listed_b = await service.list_providers(TENANT_B)
    assert listed_b == []

    # Lookup/atualização/desativação cruzados → 404 opaco (não revela existência).
    with pytest.raises(AIProviderNotFoundError):
        await service.update_provider(TENANT_B, created.id, _create_request(), actor="admin-b")
    with pytest.raises(AIProviderNotFoundError):
        await service.deactivate_provider(TENANT_B, created.id, actor="admin-b")
    assert await repository.find_by_id(TENANT_B, created.id) is None

    # Documento persistido apenas no tenant A, com a chave cifrada (REQ-AI-007).
    stored = await database["ai_providers"].find_one({"id": created.id})
    assert stored is not None
    assert stored["tenant_id"] == TENANT_A
    assert stored["api_key_ciphertext"] != API_KEY

    # Outro tenant pode cadastrar provedor com o MESMO nome (único por tenant).
    created_b = await service.create_provider(TENANT_B, _create_request(), actor="admin-b")
    assert created_b.name == created.name
    assert created_b.id != created.id


# SDD: SEC-007/R-16 (A-4) — seleção ÚNICA por tenant com upsert atômico de
# documento único: seleções concorrentes não criam dois "provedores em uso"
# (sem transação multi-documento).
@pytest.mark.asyncio
async def test_concurrent_selections_keep_single_document(ai_env) -> None:
    repository, service, database = ai_env
    await repository.ensure_indexes()

    first = await service.create_provider(TENANT_A, _create_request("provider-1"), actor="admin-a")
    second = await service.create_provider(
        TENANT_A, _create_request("provider-2"), actor="admin-a"
    )

    # Seleções concorrentes para o mesmo tenant (índice único tenant_id).
    await asyncio.gather(
        *(
            repository.select_provider(TENANT_A, provider.id, "admin-a", _now())
            for provider in (first, second)
            for _ in range(5)
        )
    )

    selections = await database["ai_provider_selections"].count_documents({"tenant_id": TENANT_A})
    assert selections == 1
    in_use = await repository.find_in_use_provider_id(TENANT_A)
    assert in_use in {first.id, second.id}


# SDD: REQ-AI-010/RN-AI-006 (H7) — persistência de uso: com preço na tabela,
# o registro sai com custo calculado e `price_source="table"`; sem preço,
# `cost_estimated=None` e `price_source=None` (nunca estima com dado inventado).
@pytest.mark.asyncio
async def test_usage_records_persisted_with_and_without_price(ai_env) -> None:
    _repository, _service, database = ai_env
    usage_repository = MongoAIUsageRepository(
        prices=database["ai_model_prices"],
        usage=database["ai_usage_records"],
    )
    await usage_repository.ensure_indexes()
    recorder = MongoAIUsageRecorder(usage_repository)

    # Preço semeado manualmente (H7) — atualização direta na tabela.
    await database["ai_model_prices"].insert_one(
        {
            "model": "qwen3:4b-instruct",
            "provider_kind": "ollama",
            "input_price_per_mtok": 3.0,
            "output_price_per_mtok": 15.0,
            "updated_at": _now(),
            "updated_by": "operator",
        }
    )

    await recorder.record_operation(
        tenant_id=TENANT_A,
        provider="ollama",
        model="qwen3:4b-instruct",
        operation="Assess Product Readiness",
        correlation_id="corr-integration-1",
        prompt_tokens=1000,
        completion_tokens=500,
    )
    await recorder.record_operation(
        tenant_id=TENANT_A,
        provider="ollama",
        model="modelo-sem-preco",
        operation="Assess Product Readiness",
        correlation_id="corr-integration-2",
        prompt_tokens=100,
        completion_tokens=50,
    )

    with_price = await database["ai_usage_records"].find_one({"correlation_id": "corr-integration-1"})
    without_price = await database["ai_usage_records"].find_one(
        {"correlation_id": "corr-integration-2"}
    )
    assert with_price["tenant_id"] == TENANT_A
    assert with_price["price_source"] == "table"
    assert with_price["cost_estimated"] == pytest.approx((1000 * 3.0 + 500 * 15.0) / 1_000_000)
    assert without_price["cost_estimated"] is None
    assert without_price["price_source"] is None
    assert without_price["prompt_tokens"] == 100


# SDD: plano §1.11 — `scripts/create_feature_indexes.py` cria os índices das 4
# coleções de IA (`ai_providers`, `ai_provider_selections`, `ai_model_prices`,
# `ai_usage_records`) e NÃO toca coleções de workspace (escopo da feature).
@pytest.mark.asyncio
async def test_feature_indexes_created_for_ai_collections_only() -> None:
    from scripts import create_feature_indexes

    database_name = f"fluxium_ai_indexes_{uuid4().hex}"
    client = AsyncMongoClient(_mongo_uri())
    database = client[database_name]
    original_get_database = create_feature_indexes.get_database
    create_feature_indexes.get_database = lambda: database
    try:
        # `main()` fecha o client ao final; reconectamos para as asserções.
        await create_feature_indexes.main()
    finally:
        create_feature_indexes.get_database = original_get_database

    client = AsyncMongoClient(_mongo_uri())
    database = client[database_name]
    try:
        expected = {
            "ai_providers": [
                ("ix_ai_providers_tenant_name", {"tenant_id": ASCENDING, "name": ASCENDING}),
                ("ix_ai_providers_tenant_active", {"tenant_id": ASCENDING, "active": ASCENDING}),
            ],
            "ai_provider_selections": [
                ("ix_ai_provider_selections_tenant", {"tenant_id": ASCENDING}),
            ],
            "ai_model_prices": [
                ("ix_ai_model_prices_model_provider_kind", {"model": ASCENDING, "provider_kind": ASCENDING}),
            ],
            "ai_usage_records": [
                ("ix_ai_usage_records_tenant_created_at", {"tenant_id": ASCENDING, "created_at": DESCENDING}),
                ("ix_ai_usage_records_provider_model", {"provider": ASCENDING, "model": ASCENDING}),
            ],
        }
        for collection_name, expected_indexes in expected.items():
            cursor = await database[collection_name].list_indexes()
            indexes = [index async for index in cursor]
            by_name = {index["name"]: index for index in indexes}
            for index_name, expected_key in expected_indexes:
                assert index_name in by_name, f"índice {index_name} ausente em {collection_name}"
                assert dict(by_name[index_name]["key"]) == expected_key

        # Workspaces fora do escopo do script: a coleção `workspaces` NÃO é
        # criada/tocada por `create_feature_indexes.py` (decisão do orquestrador).
        collection_names = await database.list_collection_names()
        assert "workspaces" not in collection_names
        # As 4 coleções de IA existem e foram indexadas.
        for collection_name in expected:
            assert collection_name in collection_names
    finally:
        await client.drop_database(database_name)
        await client.close()


# SDD: REQ-AI-013/SEC-005 — auditoria persistida para criação/seleção/desativação
# (resource `ai_provider`, workspace vazio — QO-002) e sem material de credencial
# em nenhum campo do evento.
@pytest.mark.asyncio
async def test_audit_events_persisted_without_credentials(ai_env) -> None:
    repository, service, database = ai_env
    await repository.ensure_indexes()

    created = await service.create_provider(TENANT_A, _create_request(), actor="admin-a")
    await service.select_provider(TENANT_A, created.id, actor="admin-a")
    await service.deactivate_provider(TENANT_A, created.id, actor="admin-a")

    cursor = database["audit_events"].find({"tenant_id": TENANT_A}).sort("created_at", 1)
    events = [event async for event in cursor]
    actions = [event["action"] for event in events]
    assert actions == ["ai_provider.created", "ai_provider.selected", "ai_provider.deactivated"]
    for event in events:
        assert event["resource"] == "ai_provider"
        assert event["resource_id"] == created.id
        assert event["workspace_id"] == ""  # aba Admin ignora workspace (QO-002)
        assert event["actor"] == "admin-a"
        # SEC-005: nenhum campo do evento contém a chave em texto claro.
        assert API_KEY not in str(event)