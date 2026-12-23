# SDD: REQ-AI-012, AC-AI-013, RN-AI-002, SEC-009, premissa H7
# Plano §6/§7 (passo 7) — seed do provedor Ollama default: idempotente
# (re-execução não duplica), cria+seleciona o default, api_key apenas por env
# (nunca argv) e SEM linhas de preço (tabela manual — H7/RN-AI-006).
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.features.ai_gateway.providers.ollama import LOCAL_API_KEY_PLACEHOLDER
from app.features.ai_providers.crypto import APIKeyCipher
from app.features.ai_providers.service import AIProviderService
from scripts.seed_default_provider import (
    DEFAULT_PROVIDER_NAME,
    SEED_SUBJECT,
    parse_args,
    resolve_api_key,
    seed_default_provider,
)


TEST_MASTER_SECRET = "seed-test-master-secret-0123456789"
SEED_API_KEY = "sk-ollama-seed-key"
BASE_URL = "http://localhost:11434"
MODEL = "qwen3:4b-instruct"
TENANT = "tenant-1"


class FakeAIProviderRepository:
    # Fake mínimo do repositório de cadastro (mesma semântica do fake da suíte
    # de serviço: um documento de seleção por tenant — replace_one/upsert).
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, Any]] = {}
        self.selections: dict[str, dict[str, Any]] = {}

    async def find_by_tenant(self, tenant_id: str, limit: int) -> list[dict[str, Any]]:
        documents = [d for d in self.documents.values() if d["tenant_id"] == tenant_id]
        return sorted(documents, key=lambda item: item["created_at"])[:limit]

    async def find_by_id(self, tenant_id: str, provider_id: str) -> dict[str, Any] | None:
        document = self.documents.get(provider_id)
        if document is None or document["tenant_id"] != tenant_id:
            return None
        return document

    async def find_by_name(self, tenant_id: str, name: str) -> dict[str, Any] | None:
        for document in self.documents.values():
            if document["tenant_id"] == tenant_id and document["name"] == name:
                return document
        return None

    async def find_in_use_provider_id(self, tenant_id: str) -> str | None:
        selection = self.selections.get(tenant_id)
        return selection["provider_id"] if selection else None

    async def create(self, document: dict[str, Any]) -> None:
        self.documents[document["id"]] = document

    async def update_fields(
        self, tenant_id: str, provider_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        document = self.documents.get(provider_id)
        if document is None or document["tenant_id"] != tenant_id:
            return None
        document.update(updates)
        return document

    async def select_provider(
        self, tenant_id: str, provider_id: str, actor: str, selected_at: datetime
    ) -> None:
        self.selections[tenant_id] = {
            "tenant_id": tenant_id,
            "provider_id": provider_id,
            "selected_at": selected_at,
            "selected_by": actor,
        }


class RecordingAuditService:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def record(self, **kwargs: Any) -> None:
        self.events.append(kwargs)


def _service(repository: FakeAIProviderRepository, audit: RecordingAuditService | None = None) -> AIProviderService:
    return AIProviderService(
        repository,
        APIKeyCipher(TEST_MASTER_SECRET),
        audit=audit,
    )


def _seed_document(repository: FakeAIProviderRepository, *, active: bool) -> str:
    # Documento pré-existente (cipher real para que list_providers consiga
    # mascarar a chave); retorna o id.
    now = datetime.now(UTC)
    provider_id = "existing-provider-id"
    repository.documents[provider_id] = {
        "id": provider_id,
        "tenant_id": TENANT,
        "name": DEFAULT_PROVIDER_NAME,
        "kind": "ollama",
        "base_url": BASE_URL,
        "model": MODEL,
        "api_key_ciphertext": APIKeyCipher(TEST_MASTER_SECRET).encrypt(SEED_API_KEY),
        "active": active,
        "created_at": now,
        "updated_at": now,
        "created_by": "operator",
        "updated_by": "operator",
    }
    return provider_id


async def _seed(service: AIProviderService, api_key: str = SEED_API_KEY) -> int:
    return await seed_default_provider(
        service=service,
        tenant_id=TENANT,
        provider_name=DEFAULT_PROVIDER_NAME,
        api_key=api_key,
        base_url=BASE_URL,
        model=MODEL,
    )


# SDD: AC-AI-013 — o seed cria o provedor Ollama default e o seleciona como em
# uso; a api_key é criptografada (ciphertext ≠ texto claro) e as operações são
# auditadas (REQ-AI-013).
@pytest.mark.asyncio
async def test_seed_creates_and_selects_default_provider() -> None:
    repository = FakeAIProviderRepository()
    audit = RecordingAuditService()
    service = _service(repository, audit)

    exit_code = await _seed(service)

    assert exit_code == 0
    assert len(repository.documents) == 1
    document = next(iter(repository.documents.values()))
    assert document["name"] == DEFAULT_PROVIDER_NAME
    assert document["kind"] == "ollama"
    assert document["base_url"] == BASE_URL
    assert document["model"] == MODEL
    assert document["active"] is True
    assert document["created_by"] == SEED_SUBJECT
    # SDD: REQ-AI-007 — chave em repouso criptografada (nunca texto claro).
    assert document["api_key_ciphertext"] != SEED_API_KEY
    assert APIKeyCipher(TEST_MASTER_SECRET).decrypt(document["api_key_ciphertext"]) == SEED_API_KEY
    # Seleção em uso aponta para o provedor semeado.
    selection = repository.selections[TENANT]
    assert selection["provider_id"] == document["id"]
    assert selection["selected_by"] == SEED_SUBJECT
    # SDD: REQ-AI-013 — criação + seleção auditadas, sem material de credencial.
    actions = [event["action"] for event in audit.events]
    assert actions == ["ai_provider.created", "ai_provider.selected"]
    for event in audit.events:
        assert SEED_API_KEY not in str(event.get("metadata", {}))


# SDD: AC-AI-013 — idempotência: re-execução com seleção em uso existente não
# duplica nem sobrescreve a seleção (exit code 1, mensagem clara).
@pytest.mark.asyncio
async def test_seed_is_idempotent_when_a_selection_exists() -> None:
    repository = FakeAIProviderRepository()
    service = _service(repository)

    first = await _seed(service)
    second = await _seed(service)

    assert first == 0
    assert second == 1
    assert len(repository.documents) == 1
    assert len(repository.selections) == 1


# SDD: AC-AI-013 — provedor default já existente e ativo, mas sem seleção: o
# seed o seleciona sem criar duplicado (nome único por tenant).
@pytest.mark.asyncio
async def test_seed_selects_existing_active_provider_without_duplicating() -> None:
    repository = FakeAIProviderRepository()
    provider_id = _seed_document(repository, active=True)
    service = _service(repository)

    exit_code = await _seed(service)

    assert exit_code == 0
    assert len(repository.documents) == 1
    assert repository.selections[TENANT]["provider_id"] == provider_id


# SDD: RN-AI-007/AC-AI-013 — provedor default existente mas INATIVO: o seed não
# reativa nem cria duplicado; decisão de reativação é do operador (exit 1).
@pytest.mark.asyncio
async def test_seed_does_not_overwrite_or_reactivate_inactive_default() -> None:
    repository = FakeAIProviderRepository()
    provider_id = _seed_document(repository, active=False)
    service = _service(repository)

    exit_code = await _seed(service)

    assert exit_code == 1
    assert len(repository.documents) == 1
    assert repository.documents[provider_id]["active"] is False
    assert TENANT not in repository.selections


# SDD: SEC-009/RN-AI-002 — sem env explícita, a api_key usa o placeholder
# documentado aceito para o kind ollama (D6/A-10).
def test_resolve_api_key_falls_back_to_placeholder(monkeypatch) -> None:
    monkeypatch.delenv("FLUXIUM_SEED_AI_PROVIDER_API_KEY", raising=False)
    monkeypatch.delenv("FLUXIUM_SEED_PROVIDER_API_KEY", raising=False)

    assert resolve_api_key() == LOCAL_API_KEY_PLACEHOLDER


# SDD: SEC-009 — a api_key é lida APENAS de variável de ambiente (nome do
# orquestrador ou alternativa do plano); nunca de argv.
def test_resolve_api_key_reads_env_variables(monkeypatch) -> None:
    monkeypatch.setenv("FLUXIUM_SEED_AI_PROVIDER_API_KEY", "sk-from-primary-env")
    monkeypatch.setenv("FLUXIUM_SEED_PROVIDER_API_KEY", "sk-from-alt-env")
    assert resolve_api_key() == "sk-from-primary-env"

    monkeypatch.delenv("FLUXIUM_SEED_AI_PROVIDER_API_KEY")
    assert resolve_api_key() == "sk-from-alt-env"


def test_parse_args_never_exposes_api_key() -> None:
    # SEC-009: o parser não aceita api_key (nem posição opcional) — segredo fora
    # de argv, protegido contra exposição em `ps`/shell history.
    args = parse_args([])
    assert not hasattr(args, "api_key")
    assert args.tenant_id == "tenant-1"
    assert args.provider_name == DEFAULT_PROVIDER_NAME


# SDD: premissa H7/RN-AI-006 — o seed NÃO cria linhas de preço: a tabela
# `ai_model_prices` é atualizada manualmente no piloto (decisão do orquestrador).
# Verifica o código (linhas sem comentário), já que o comentário do script
# documenta explicitamente que a tabela NÃO é semeada.
def test_seed_script_does_not_touch_price_table() -> None:
    source = Path(__file__).resolve().parents[2].joinpath(
        "scripts", "seed_default_provider.py"
    ).read_text(encoding="utf-8")
    code = "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith("#")
    )
    assert "ai_model_prices" not in code
    assert "input_price_per_mtok" not in code
    assert "find_price" not in code