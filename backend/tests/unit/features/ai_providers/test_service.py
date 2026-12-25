# SDD: REQ-AI-001..005, REQ-AI-009, REQ-AI-013, RN-AI-001..004, NFR-AI-001/002,
# AC-AI-001, AC-AI-003, AC-AI-004, AC-AI-005, AC-AI-006, AC-AI-008, AC-AI-009,
# AC-AI-010, AC-AI-014
import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from pymongo.errors import DuplicateKeyError

from app.features.ai_gateway.domain.entities import ProviderGeneration
from app.features.ai_gateway.errors import AIProviderError, AIProviderNotActiveError
from app.features.ai_gateway.service import AIGatewayService
from app.features.ai_providers.crypto import AIKeysNotConfiguredError, APIKeyCipher
from app.features.ai_providers.domain.entities import AIProviderConfig
from app.features.ai_providers.errors import (
    AIProviderDuplicateNameError,
    AIProviderInvalidKeyError,
    AIProviderNotFoundError,
)
from app.features.ai_providers.errors import (
    AIProviderNotActiveError as ManagementNotActiveError,
)
from app.features.ai_providers.errors import AIProviderValidationError
from app.features.ai_providers.registry import TenantProviderResolver
from app.features.ai_providers.schemas.requests import (
    CreateAIProviderRequest,
    UpdateAIProviderRequest,
)
from app.features.ai_providers.service import AIProviderService

TEST_MASTER_SECRET = "unit-test-master-secret-0123456789"
SECRET_API_KEY = "sk-ant-api03-top-secret-value"


class FakeAIProviderRepository:
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, Any]] = {}
        self.selections: dict[str, dict[str, Any]] = {}

    async def find_by_tenant(self, tenant_id: str, limit: int) -> list[dict[str, Any]]:
        documents = [
            document
            for document in self.documents.values()
            if document["tenant_id"] == tenant_id
        ]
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

    # SDD: SEC-007 — semântica de `replace_one(..., upsert=True)`: um documento
    # por tenant (a atomicidade real é verificada na integração Mongo — passo 5).
    async def select_provider(
        self, tenant_id: str, provider_id: str, actor: str, selected_at: datetime
    ) -> None:
        self.selections[tenant_id] = {
            "tenant_id": tenant_id,
            "provider_id": provider_id,
            "selected_at": selected_at,
            "selected_by": actor,
        }


class FakeAuditService:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def record(self, **kwargs: Any) -> None:
        self.events.append(kwargs)


class FakeConnectionProvider:
    name = "fake"

    def __init__(self, reason: str = "ok", error: Exception | None = None) -> None:
        self.reason = reason
        self.error = error

    async def test_connection(self) -> str:
        if self.error is not None:
            raise self.error
        return self.reason


class FakeGenerateProvider:
    name = "fake"

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls = 0

    async def generate(self, command) -> ProviderGeneration:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return ProviderGeneration({"ok": True}, self.name, "fake-model")


def _cipher() -> APIKeyCipher:
    return APIKeyCipher(TEST_MASTER_SECRET)


def _service(
    repository: FakeAIProviderRepository | None = None,
    *,
    provider_factory=None,
) -> tuple[AIProviderService, FakeAIProviderRepository, FakeAuditService]:
    repository = repository or FakeAIProviderRepository()
    audit = FakeAuditService()
    service = AIProviderService(
        repository,
        _cipher(),
        audit=audit,
        provider_factory=provider_factory,
    )
    return service, repository, audit


def _create_request(**overrides) -> CreateAIProviderRequest:
    base = {
        "name": "provedor-teste",
        "kind": "anthropic",
        "base_url": "https://api.anthropic.com",
        "model": "claude-sonnet",
        "api_key": SECRET_API_KEY,
    }
    base.update(overrides)
    return CreateAIProviderRequest(**base)


# SDD: AC-AI-001 — listagem isolada por tenant; sem chave em claro (apenas masking).
async def test_list_returns_only_tenant_providers_with_masked_key() -> None:
    service, repository, _ = _service()
    await service.create_provider("tenant-1", _create_request(name="meu-provedor"), "admin-1")
    await service.create_provider(
        "tenant-2",
        _create_request(name="provedor-alheio", base_url="https://api.outro.com"),
        "admin-2",
    )

    providers = await service.list_providers("tenant-1")

    assert [provider.name for provider in providers] == ["meu-provedor"]
    assert "api_key" not in type(providers[0]).model_fields
    assert providers[0].api_key_masked == "sk-***"
    assert SECRET_API_KEY not in providers[0].model_dump_json()


# SDD: SEC-006 — listagem com limite explícito propagado ao repositório.
async def test_list_respects_limit() -> None:
    service, repository, _ = _service()
    for index in range(5):
        await service.create_provider(
            "tenant-1", _create_request(name=f"provedor-{index}"), "admin-1"
        )

    providers = await service.list_providers("tenant-1", limit=2)

    assert len(providers) == 2


# SDD: AC-AI-003 — criação válida aparece na listagem; chave criptografada; auditada.
async def test_create_valid_provider_is_listed_encrypted_and_audited() -> None:
    service, repository, audit = _service()

    response = await service.create_provider("tenant-1", _create_request(), "admin-1")

    document = repository.documents[response.id]
    assert document["api_key_ciphertext"] != SECRET_API_KEY
    assert _cipher().decrypt(document["api_key_ciphertext"]) == SECRET_API_KEY
    assert response.active is True
    assert response.in_use is False
    actions = [event["action"] for event in audit.events]
    assert actions == ["ai_provider.created"]
    event = audit.events[0]
    assert event["actor"] == "admin-1"
    assert event["resource"] == "ai_provider"
    # SDD: SEC-005 — metadados de auditoria sem segredo.
    assert SECRET_API_KEY not in str(event)


# SDD: AC-AI-003 — kind inválido rejeitado (422 tipado).
async def test_create_with_invalid_kind_is_rejected() -> None:
    service, _, _ = _service()

    with pytest.raises(AIProviderValidationError):
        await service.create_provider("tenant-1", _create_request(kind="openai"), "admin-1")


# SDD: AC-AI-003 — nome duplicado no tenant rejeitado (409).
async def test_create_with_duplicate_name_is_rejected() -> None:
    service, _, _ = _service()
    await service.create_provider("tenant-1", _create_request(name="repetido"), "admin-1")

    with pytest.raises(AIProviderDuplicateNameError):
        await service.create_provider("tenant-1", _create_request(name="repetido"), "admin-1")


# SDD: RN-AI-003 — model arbitrário aceito sem allowlist (decisão D8).
async def test_create_accepts_arbitrary_model_without_allowlist() -> None:
    service, _, _ = _service()

    response = await service.create_provider(
        "tenant-1", _create_request(model="modelo-qualquer-v3"), "admin-1"
    )

    assert response.model == "modelo-qualquer-v3"


# SDD: AC-AI-008 — api_key ausente rejeitada para os três kinds (422 tipado).
@pytest.mark.parametrize("kind", ["ollama", "anthropic", "openai_compatible"])
async def test_create_without_api_key_is_rejected_for_every_kind(kind: str) -> None:
    service, _, _ = _service()
    base_url = "http://ollama:11434" if kind == "ollama" else "https://api.exemplo.com"

    with pytest.raises(AIProviderInvalidKeyError):
        await service.create_provider(
            "tenant-1",
            _create_request(kind=kind, base_url=base_url, api_key=""),
            "admin-1",
        )


# SDD: AC-AI-008 — sem chave-mestra, fail-closed (nenhuma escrita em texto claro).
def test_service_without_master_key_fails_closed() -> None:
    with pytest.raises(AIKeysNotConfiguredError):
        APIKeyCipher("")


# SDD: SEC-002 — kind de nuvem com http:// rejeitado; ollama com http:// aceito.
async def test_create_cloud_provider_with_http_is_rejected() -> None:
    service, _, _ = _service()

    with pytest.raises(AIProviderValidationError):
        await service.create_provider(
            "tenant-1", _create_request(base_url="http://api.exemplo.com"), "admin-1"
        )

    response = await service.create_provider(
        "tenant-1",
        _create_request(kind="ollama", base_url="http://ollama:11434", api_key="local-not-required"),
        "admin-1",
    )
    assert response.kind == "ollama"


# SDD: REQ-HN-001, RN-HN-001, AC-HN-001 — criação openai_compatible com http
# em IP literal RFC1918 é aceita, auditada e com masking.
async def test_create_openai_compatible_http_private_literal() -> None:
    service, _, audit = _service()

    response = await service.create_provider(
        "tenant-1",
        _create_request(
            kind="openai_compatible",
            base_url="http://192.168.0.238:8080",
            model="strata-local",
        ),
        "admin-1",
    )

    assert response.kind == "openai_compatible"
    assert response.base_url == "http://192.168.0.238:8080"
    assert response.api_key_masked == "sk-***"
    assert SECRET_API_KEY not in response.model_dump_json()
    assert [event["action"] for event in audit.events] == ["ai_provider.created"]


# SDD: REQ-HN-001, RN-HN-001, AC-HN-001 — alteração para http em IP literal
# RFC1918 é aceita e auditada.
async def test_update_to_http_private_literal() -> None:
    service, _, audit = _service()
    created = await service.create_provider(
        "tenant-1",
        _create_request(kind="openai_compatible", base_url="https://api.exemplo.com"),
        "admin-1",
    )

    updated = await service.update_provider(
        "tenant-1",
        created.id,
        UpdateAIProviderRequest(base_url="http://10.0.0.5:8080"),
        "admin-1",
    )

    assert updated.base_url == "http://10.0.0.5:8080"
    assert [event["action"] for event in audit.events] == [
        "ai_provider.created",
        "ai_provider.updated",
    ]


# SDD: REQ-HN-001, RN-HN-001, AC-HN-002 — criação com hostname continua
# rejeitada mesmo que o hostname resolvesse para faixa privada (IP literal apenas).
async def test_create_openai_compatible_http_hostname_is_rejected() -> None:
    service, _, _ = _service()

    with pytest.raises(AIProviderValidationError):
        await service.create_provider(
            "tenant-1",
            _create_request(kind="openai_compatible", base_url="http://api.exemplo.com"),
            "admin-1",
        )


# SDD: REQ-HN-002, AC-HN-003 — criação anthropic com http em IP privado
# continua rejeitada.
async def test_create_anthropic_http_private_literal_is_rejected() -> None:
    service, _, _ = _service()

    with pytest.raises(AIProviderValidationError):
        await service.create_provider(
            "tenant-1",
            _create_request(kind="anthropic", base_url="http://192.168.0.238:8080"),
            "admin-1",
        )


# SDD: REQ-HN-004, RN-HN-002, AC-HN-006 — criação via http RFC1918 mantém
# criptografia em repouso, masking e não eco da chave em resposta/auditoria.
async def test_create_openai_compatible_http_private_keeps_masking_and_encryption() -> None:
    service, repository, audit = _service()

    response = await service.create_provider(
        "tenant-1",
        _create_request(
            kind="openai_compatible",
            base_url="http://192.168.0.238:8080",
            model="strata-local",
        ),
        "admin-1",
    )

    document = repository.documents[response.id]
    assert document["api_key_ciphertext"] != SECRET_API_KEY
    assert _cipher().decrypt(document["api_key_ciphertext"]) == SECRET_API_KEY
    assert response.api_key_masked == "sk-***"
    assert SECRET_API_KEY not in response.model_dump_json()
    assert SECRET_API_KEY not in str(audit.events[0])


# SDD: AC-AI-004 — alteração auditada e vale para operações subsequentes (R-4:
# o resolver reconstrói o provider a partir do cadastro — sem cache congelado).
async def test_update_is_audited_and_applies_to_subsequent_operations() -> None:
    service, repository, audit = _service()
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")

    updated = await service.update_provider(
        "tenant-1",
        response.id,
        UpdateAIProviderRequest(
            base_url="https://nova-api.exemplo.com",
            model="modelo-novo",
            api_key="sk-nova-chave",
        ),
        "admin-1",
    )

    assert updated.base_url == "https://nova-api.exemplo.com"
    assert updated.model == "modelo-novo"
    assert updated.api_key_masked == "sk-***"
    assert [event["action"] for event in audit.events] == [
        "ai_provider.created",
        "ai_provider.updated",
    ]
    # Operação de IA seguinte usa a nova configuração (resolver sem cache).
    captured: list[AIProviderConfig] = []
    resolver = TenantProviderResolver(
        repository,
        _cipher(),
        provider_factory=lambda config: captured.append(config) or FakeGenerateProvider(),
    )
    await service.select_provider("tenant-1", response.id, "admin-1")
    await resolver.resolve("tenant-1")
    assert captured[0].base_url == "https://nova-api.exemplo.com"
    assert captured[0].model == "modelo-novo"
    assert _cipher().decrypt(captured[0].api_key_ciphertext) == "sk-nova-chave"


# SDD: AC-AI-005 — desativação persiste active=false sem exclusão; seleção em uso
# é preservada (histórico — RN-AI-007) mas a resolução falha tipadamente (RN-AI-004).
async def test_deactivate_keeps_document_and_selection_but_blocks_resolution() -> None:
    service, repository, audit = _service()
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")
    await service.select_provider("tenant-1", response.id, "admin-1")

    deactivated = await service.deactivate_provider("tenant-1", response.id, "admin-1")

    assert deactivated.active is False
    assert repository.documents[response.id]["active"] is False
    assert await repository.find_in_use_provider_id("tenant-1") == response.id
    assert [event["action"] for event in audit.events] == [
        "ai_provider.created",
        "ai_provider.selected",
        "ai_provider.deactivated",
    ]
    resolver = TenantProviderResolver(repository, _cipher())
    with pytest.raises(AIProviderNotActiveError):
        await resolver.resolve("tenant-1")


# SDD: AC-AI-005 — seleção de provedor inativo rejeitada (409).
async def test_selecting_inactive_provider_is_rejected() -> None:
    service, repository, _ = _service()
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")
    await service.deactivate_provider("tenant-1", response.id, "admin-1")

    with pytest.raises(ManagementNotActiveError):
        await service.select_provider("tenant-1", response.id, "admin-1")


# SDD: AC-AI-006/SEC-007 — seleção única por tenant: duas seleções simultâneas
# resultam em um único documento em uso (upsert atômico — A-4).
async def test_concurrent_selections_keep_single_in_use_document() -> None:
    service, repository, _ = _service()
    first = await service.create_provider("tenant-1", _create_request(name="um"), "admin-1")
    second = await service.create_provider(
        "tenant-1",
        _create_request(name="dois", base_url="https://api.dois.com"),
        "admin-1",
    )

    await asyncio.gather(
        service.select_provider("tenant-1", first.id, "admin-1"),
        service.select_provider("tenant-1", second.id, "admin-2"),
    )

    assert len(repository.selections) == 1
    in_use = await repository.find_in_use_provider_id("tenant-1")
    assert in_use in {first.id, second.id}


# SDD: AC-AI-006 — falha do provedor em uso NÃO aciona fallback para outro provedor.
async def test_provider_failure_does_not_fallback_to_another_provider() -> None:
    service, repository, _ = _service()
    failing = await service.create_provider("tenant-1", _create_request(name="falho"), "admin-1")
    healthy = await service.create_provider(
        "tenant-1",
        _create_request(name="sao", base_url="https://api.sao.com"),
        "admin-1",
    )
    await service.select_provider("tenant-1", failing.id, "admin-1")
    provider = FakeGenerateProvider(error=AIProviderError("fake", "provider down"))

    def factory(config: AIProviderConfig):
        return provider

    resolver = TenantProviderResolver(repository, _cipher(), provider_factory=factory)
    gateway = AIGatewayService(resolver=resolver)

    with pytest.raises(AIProviderError):
        await gateway.generate(
            _generation_request(tenant_id="tenant-1"),
        )
    # Nenhum outro provedor foi tentado (sem retry/fallback — RN-AI-001/D7).
    assert provider.calls == 1
    assert healthy.active is True


def _generation_request(**overrides):
    from app.features.ai_gateway.schemas.requests import AIGenerationRequest

    base = {
        "task": "assess",
        "prompt_version": "p1",
        "context_version": "c1",
    }
    base.update(overrides)
    return AIGenerationRequest(**base)


# SDD: AC-AI-010 — teste de conexão: sucesso/falha com motivo; sem alterar estado.
@pytest.mark.parametrize(
    ("reason", "expected_ok"),
    [("ok", True), ("unavailable", False), ("auth_failed", False)],
)
async def test_test_connection_reports_reason_without_changing_state(reason: str, expected_ok: bool) -> None:
    service, repository, audit = _service(
        provider_factory=lambda config: FakeConnectionProvider(reason=reason)
    )
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")
    await service.select_provider("tenant-1", response.id, "admin-1")

    result = await service.test_connection("tenant-1", response.id, "admin-1")

    assert result.ok is expected_ok
    assert result.reason == reason
    # Estado do provedor e da seleção inalterados (REQ-AI-009).
    assert repository.documents[response.id]["active"] is True
    assert await repository.find_in_use_provider_id("tenant-1") == response.id
    assert [event["action"] for event in audit.events] == [
        "ai_provider.created",
        "ai_provider.selected",
        "ai_provider.tested",
    ]
    # SDD: SEC-005 — evento de auditoria sem material credencial.
    assert SECRET_API_KEY not in str(audit.events[-1])


# SDD: AC-AI-009/AC-AI-010 — erro no teste de conexão vira motivo genérico, sem
# vazar a credencial (R-18/SEC-004).
async def test_test_connection_failure_does_not_echo_key() -> None:
    service, _, audit = _service(
        provider_factory=lambda config: FakeConnectionProvider(
            error=RuntimeError(f"connection to {SECRET_API_KEY} failed")
        )
    )
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")

    result = await service.test_connection("tenant-1", response.id, "admin-1")

    assert result.ok is False
    assert result.reason == "unavailable"
    assert SECRET_API_KEY not in result.model_dump_json()
    assert SECRET_API_KEY not in str(audit.events[-1])


# SDD: SEC-008 — acesso cross-tenant devolve 404 opaco (não 403 com vazamento).
@pytest.mark.parametrize(
    "operation",
    ["update", "deactivate", "select", "test_connection"],
)
async def test_cross_tenant_operations_return_opaque_not_found(operation: str) -> None:
    service, _, _ = _service(provider_factory=lambda config: FakeConnectionProvider())
    foreign = await service.create_provider(
        "tenant-2", _create_request(name="provedor-alheio"), "admin-2"
    )

    with pytest.raises(AIProviderNotFoundError):
        if operation == "update":
            await service.update_provider(
                "tenant-1", foreign.id, UpdateAIProviderRequest(model="x"), "admin-1"
            )
        elif operation == "deactivate":
            await service.deactivate_provider("tenant-1", foreign.id, "admin-1")
        elif operation == "select":
            await service.select_provider("tenant-1", foreign.id, "admin-1")
        else:
            await service.test_connection("tenant-1", foreign.id, "admin-1")


# SDD: AC-AI-014 — cada operação de gestão emite evento via AuditService.
async def test_management_operations_emit_audit_events() -> None:
    service, _, audit = _service(provider_factory=lambda config: FakeConnectionProvider())
    response = await service.create_provider("tenant-1", _create_request(), "admin-1")
    await service.update_provider("tenant-1", response.id, UpdateAIProviderRequest(model="m2"), "admin-1")
    await service.select_provider("tenant-1", response.id, "admin-1")
    await service.test_connection("tenant-1", response.id, "admin-1")
    await service.deactivate_provider("tenant-1", response.id, "admin-1")

    assert [event["action"] for event in audit.events] == [
        "ai_provider.created",
        "ai_provider.updated",
        "ai_provider.selected",
        "ai_provider.tested",
        "ai_provider.deactivated",
    ]
    for event in audit.events:
        assert event["tenant_id"] == "tenant-1"
        assert event["resource"] == "ai_provider"
        assert event["actor"] == "admin-1"
        assert SECRET_API_KEY not in str(event)


# SDD: REQ-AI-008/NFR-AI-002 (achado M-2 do code review) — ciphertext
# corrompido (ex.: rotação de chave incompleta) NÃO pode derrubar a listagem
# inteira com 500 all-or-nothing: fallback por linha com marcador explícito
# `unavailable` + log warning sem segredo; as demais linhas seguem normais.
async def test_list_survives_corrupted_ciphertext_with_line_marker(caplog) -> None:
    service, repository, _ = _service()
    healthy = await service.create_provider("tenant-1", _create_request(name="saudavel"), "admin-1")
    broken = await service.create_provider("tenant-1", _create_request(name="corrompido"), "admin-1")
    # Corrompe APENAS o ciphertext de um documento (simula rotação incompleta).
    repository.documents[broken.id]["api_key_ciphertext"] = "gAAAAAnot-a-valid-fernet-token"

    with caplog.at_level("WARNING", logger="app.features.ai_providers.service"):
        providers = await service.list_providers("tenant-1")

    assert [provider.name for provider in providers] == ["saudavel", "corrompido"]
    by_name = {provider.name: provider for provider in providers}
    assert by_name["saudavel"].api_key_masked == "sk-***"
    assert by_name["corrompido"].api_key_masked == "unavailable"
    # O marcador não contém material da chave nem do ciphertext.
    assert SECRET_API_KEY not in str(by_name["corrompido"])
    assert "not-a-valid-fernet-token" not in str(by_name["corrompido"])
    # Diagnóstico em log, sem segredo.
    warnings = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
    assert any("could not be decrypted" in message for message in warnings)
    assert not any(SECRET_API_KEY in message for message in warnings)


async def test_update_response_survives_corrupted_ciphertext_with_marker() -> None:
    service, repository, _ = _service()
    created = await service.create_provider("tenant-1", _create_request(), "admin-1")
    repository.documents[created.id]["api_key_ciphertext"] = "corrupted"

    response = await service.update_provider(
        "tenant-1", created.id, UpdateAIProviderRequest(model="novo-modelo"), "admin-1"
    )

    assert response.api_key_masked == "unavailable"


# SDD: REQ-AI-002/003 (achado L-1 do code review) — corrida entre o
# check-then-insert e o insert: `DuplicateKeyError` do Mongo (índice único
# `tenant_id+name`) vira erro tipado (o router mapeia para 409), não 500.
class _DuplicateOnCreateRepository(FakeAIProviderRepository):
    async def create(self, document: dict[str, Any]) -> None:
        raise DuplicateKeyError("E11000 duplicate key error", 11000)


class _DuplicateOnUpdateRepository(FakeAIProviderRepository):
    async def update_fields(
        self, tenant_id: str, provider_id: str, updates: dict[str, Any]
    ) -> dict[str, Any] | None:
        raise DuplicateKeyError("E11000 duplicate key error", 11000)


async def test_create_duplicate_key_race_maps_to_typed_conflict() -> None:
    service, _, _ = _service(repository=_DuplicateOnCreateRepository())

    with pytest.raises(AIProviderDuplicateNameError):
        await service.create_provider("tenant-1", _create_request(), "admin-1")


async def test_rename_duplicate_key_race_maps_to_typed_conflict() -> None:
    seed_service, repository, _ = _service()
    created = await seed_service.create_provider("tenant-1", _create_request(name="original"), "admin-1")
    racing = _DuplicateOnUpdateRepository()
    racing.documents.update(repository.documents)
    service, _, _ = _service(repository=racing)

    with pytest.raises(AIProviderDuplicateNameError):
        await service.update_provider(
            "tenant-1", created.id, UpdateAIProviderRequest(name="concorrente"), "admin-1"
        )